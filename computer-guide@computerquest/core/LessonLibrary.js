import GLib from 'gi://GLib';
import Gio from 'gi://Gio';


// Discovers lesson files from two locations and merges them:
//
//   1. The lessons bundled with the extension itself, at
//      <extension>/lessons/.
//
//   2. An external, user-writable directory at
//      ~/.local/share/nova/lessons/ -- this can simply be a git
//      checkout. Running `git pull` there (even while Nova is
//      running) lets new or updated lessons reach the device
//      without ever touching the extension package itself.
//      "reload()" picks up such a pull without needing to
//      restart the extension.
//
// A lesson id present in both locations uses the external copy,
// so a pulled update can also patch a built-in lesson, not just
// add new ones.
export class LessonLibrary {

    constructor(extensionPath) {

        this._bundledDir = Gio.File.new_for_path(
            `${extensionPath}/lessons`
        );

        this._externalDir = Gio.File.new_for_path(
            GLib.build_filenamev([
                GLib.get_user_data_dir(),
                'nova',
                'lessons'
            ])
        );

        this.reload();
    }


    // Re-scans both directories from scratch. Existing
    // LessonManager instances keep whatever lesson object they
    // already loaded -- only future getLesson() calls see the
    // refreshed content, so this is safe to call at any time.
    reload() {

        this._lessons = new Map();

        this._loadDirectory(this._bundledDir);
        this._loadDirectory(this._externalDir);

        this._buildIndexes();
    }


    _loadDirectory(dir) {

        let enumerator;

        try {

            enumerator = dir.enumerate_children(
                'standard::name,standard::type',
                Gio.FileQueryInfoFlags.NONE,
                null
            );

        } catch (e) {

            // Directory doesn't exist yet -- perfectly normal
            // for the external lessons directory before it's
            // ever been git-cloned into.
            return;
        }


        let info;

        while ((info = enumerator.next_file(null)) !== null) {

            let name = info.get_name();

            if (!name.endsWith('.json'))
                continue;


            try {

                let lesson =
                    this._parseLesson(dir.get_child(name));

                if (lesson && lesson.id)
                    this._lessons.set(lesson.id, lesson);

            } catch (e) {

                console.error(
                    `Nova: failed to load lesson "${name}": ${e}`
                );
            }
        }
    }


    _parseLesson(file) {

        let [, contents] = file.load_contents(null);

        let decoder = new TextDecoder('utf-8');

        let text =
            contents instanceof Uint8Array
                ? decoder.decode(contents)
                : decoder.decode(contents.get_data());


        return JSON.parse(text);
    }


    _buildIndexes() {

        let onboarding = [];

        this._appTriggerMap = new Map();


        for (let lesson of this._lessons.values()) {

            let trigger = lesson.trigger;

            if (!trigger)
                continue;


            if (trigger.type === 'onboarding') {

                onboarding.push({
                    id: lesson.id,
                    order: trigger.order ?? 0
                });

            } else if (
                trigger.type === 'app-open' &&
                trigger.appId
            ) {

                this._appTriggerMap.set(
                    trigger.appId,
                    lesson.id
                );
            }
        }


        onboarding.sort((a, b) => a.order - b.order);

        this._onboardingQueue =
            onboarding.map(entry => entry.id);
    }


    getLesson(id) {

        return this._lessons.get(id) ?? null;
    }


    getAllLessons() {

        return Array.from(this._lessons.values());
    }


    getOnboardingQueue() {

        return this._onboardingQueue;
    }


    getNextOnboardingLesson(currentId) {

        let index =
            this._onboardingQueue.indexOf(currentId);

        if (index === -1)
            return null;


        return this._onboardingQueue[index + 1] ?? null;
    }


    getLessonIdForApp(appId) {

        return this._appTriggerMap.get(appId) ?? null;
    }
}
