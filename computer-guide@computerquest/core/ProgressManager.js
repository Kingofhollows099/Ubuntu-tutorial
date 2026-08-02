import GLib from 'gi://GLib';
import Gio from 'gi://Gio';


// Handles all reading and writing of Nova's progress file.
// Kept separate from LessonManager so file I/O concerns don't
// get tangled up with lesson/page logic.
export class ProgressManager {

    constructor() {

        // GLib.get_user_data_dir() resolves to $XDG_DATA_HOME,
        // falling back to ~/.local/share -- this is the correct,
        // portable way to find that path rather than hardcoding
        // "~/.local/share", since it respects any custom XDG
        // configuration the user has set.
        this._dir = Gio.File.new_for_path(
            GLib.build_filenamev([
                GLib.get_user_data_dir(),
                'nova'
            ])
        );

        this._file = this._dir.get_child('progress.json');

        this._data = this._load();
    }


    _load() {

        try {

            let [, contents] =
                this._file.load_contents(null);


            let decoder = new TextDecoder('utf-8');

            let text =
                contents instanceof Uint8Array
                    ? decoder.decode(contents)
                    : decoder.decode(contents.get_data());


            let data = JSON.parse(text);


            if (!data.lessons)
                data.lessons = {};


            return data;

        } catch (e) {

            // No progress file yet (first run), or it's
            // unreadable/corrupt -- start fresh rather than
            // crashing Nova over it.
            return { lessons: {} };
        }
    }


    _save() {

        try {

            if (!this._dir.query_exists(null))
                this._dir.make_directory_with_parents(null);


            let encoder = new TextEncoder();

            let bytes = encoder.encode(
                JSON.stringify(this._data, null, 2)
            );


            this._file.replace_contents(
                bytes,
                null,
                false,
                Gio.FileCreateFlags.REPLACE_DESTINATION,
                null
            );

        } catch (e) {

            console.error(
                `Nova: failed to save progress: ${e}`
            );
        }
    }


    // Returns (creating if necessary) the progress record for
    // a given lesson id. Also backfills any fields an older
    // version of this file might be missing, so upgrading Nova
    // doesn't require wiping existing progress.
    getLessonProgress(lessonId) {

        if (!this._data.lessons[lessonId]) {

            this._data.lessons[lessonId] = {
                currentPage: 0,
                completedRequirements: [],
                started: false,
                completed: false
            };

        } else {

            let progress = this._data.lessons[lessonId];

            if (progress.completedRequirements === undefined)
                progress.completedRequirements = [];

            if (progress.started === undefined)
                progress.started = false;

            if (progress.completed === undefined)
                progress.completed = false;
        }


        return this._data.lessons[lessonId];
    }


    // Marks a lesson as having been opened at all -- distinct
    // from "completed", since the tutorial menu needs to show
    // "in progress" for a lesson she's partway through, not just
    // "done" or "untouched".
    markStarted(lessonId) {

        let progress =
            this.getLessonProgress(lessonId);

        if (!progress.started) {

            progress.started = true;

            this._save();
        }
    }


    // Marks a lesson fully completed. Returns true only the
    // first time this happens for a given lesson -- callers use
    // that to distinguish "just finished it" from "revisited a
    // lesson she'd already finished", since only the former
    // should trigger auto-advancing to the next onboarding lesson.
    markCompleted(lessonId) {

        let progress =
            this.getLessonProgress(lessonId);

        if (!progress.completed) {

            progress.completed = true;

            this._save();

            return true;
        }


        return false;
    }


    isCompleted(lessonId) {

        return this.getLessonProgress(lessonId).completed === true;
    }


    // 'not-started' | 'in-progress' | 'completed' -- drives the
    // tutorial menu's status markers.
    getStatus(lessonId) {

        let progress =
            this.getLessonProgress(lessonId);

        if (progress.completed)
            return 'completed';

        if (progress.started)
            return 'in-progress';

        return 'not-started';
    }


    setCurrentPage(lessonId, pageIndex) {

        let progress =
            this.getLessonProgress(lessonId);

        progress.currentPage = pageIndex;

        this._save();
    }


    // Marks a page's action requirement as permanently
    // satisfied. Once true, it stays true -- revisiting the
    // page (e.g. via the Back button) will never re-lock it.
    completeRequirement(lessonId, pageIndex) {

        let progress =
            this.getLessonProgress(lessonId);

        if (!progress.completedRequirements.includes(pageIndex)) {

            progress.completedRequirements.push(pageIndex);

            this._save();
        }
    }


    isRequirementCompleted(lessonId, pageIndex) {

        let progress =
            this.getLessonProgress(lessonId);

        return progress.completedRequirements
            .includes(pageIndex);
    }
}
