import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import GLib from 'gi://GLib';

import { NovaWindow } from './ui/novaWindow.js';


const STATUS_MARKER = {
    'completed': '✅',
    'in-progress': '▶️',
    'not-started': '⬜',
};


// Maps an app's .desktop id to the action id that should be
// reported when it's opened, for lesson pages gated on "go open
// this app". Distinct from LessonLibrary's app-open triggers
// (which open a *new* lesson) -- this instead satisfies a
// "requires" on whatever lesson page is currently showing.
const APP_OPEN_ACTIONS = {
    'org.gnome.Nautilus.desktop': 'open-files',
    'org.gnome.Settings.desktop': 'open-settings',
    'snap-store_snap-store.desktop': 'open-software',
};


export default class ComputerGuideExtension extends Extension {

    enable() {

        // Load stylesheet
        this._stylesheet = this.dir.get_child('stylesheet.css');

        let theme = St.ThemeContext
            .get_for_stage(global.stage)
            .get_theme();

        theme.load_stylesheet(this._stylesheet);


        // Create Nova
        this._novaWindow = new NovaWindow(this.path);

        this._novaWindow.onPageChanged =
            () => this._checkAlreadyRunningApps();


        // Create panel icon -- the same compass Nova uses in her
        // own header, so the icon and "Nova" are visually the
        // same thing at a glance.
        this._indicator = new PanelMenu.Button(
            0.0,
            'Nova',
            true
        );


        let icon = new St.Label({
            text: '🧭',
            style_class: 'nova-panel-icon',
            y_align: Clutter.ActorAlign.CENTER,
        });


        this._indicator.add_child(icon);


        // Our own popup menu for the tutorial list. Kept
        // separate from PanelMenu.Button's built-in menu support
        // (we passed dontCreateMenu: true above) so left-click
        // can toggle the Nova window directly without a menu
        // popping up at the same time -- right-click opens this
        // one instead.
        this._menu = new PopupMenu.PopupMenu(
            this._indicator,
            0.0,
            St.Side.TOP
        );

        // A menu manager scoped only to this menu, rather than
        // the shared Main.panel.menuManager -- that manager is
        // used by every built-in panel indicator (Wi-Fi, volume,
        // the clock...) to let you hover between already-open
        // panel menus without re-clicking each one. Sharing it
        // would sweep our menu into that same hover-to-switch
        // group, so simply hovering the icon (once any panel
        // menu had been opened) would pop ours open too.
        this._menuManager =
            new PopupMenu.PopupMenuManager(this._indicator);

        this._menuManager.addMenu(this._menu);


        // PopupMenu itself isn't a Clutter actor -- it's a JS
        // controller object owning a separate BoxPointer actor
        // (menu.actor). PanelMenu.Button parents its *own*
        // built-in menu into the stage automatically, but since
        // we bypassed that (dontCreateMenu: true) to build an
        // independent menu, nothing does that for ours -- so we
        // do it ourselves, the same way Nova's own window gets
        // into the stage.
        Main.layoutManager.addChrome(
            this._menu.actor,
            { affectsStruts: false }
        );

        this._menu.actor.hide();


        this._indicator.connect(
            'button-press-event',
            (actor, event) => {

                let button = event.get_button();


                if (button === 1) {

                    this._checkAlreadyRunningApps();

                    this._novaWindow.toggle();

                    return Clutter.EVENT_STOP;
                }


                if (button === 3) {

                    // Rebuild *before* toggling, not in response
                    // to an 'open-state-changed' signal -- the
                    // menu refuses to open at all while it has
                    // zero items, so populating it only after
                    // asking it to open never gets a chance to run.
                    this._rebuildTutorialMenu();

                    this._menu.toggle();

                    return Clutter.EVENT_STOP;
                }


                return Clutter.EVENT_PROPAGATE;
            }
        );


        Main.panel.addToStatusArea(
            'nova-guide',
            this._indicator
        );


        // Watches for newly opened windows so app-triggered
        // lessons (e.g. browser-basics, the first time LibreWolf
        // opens) actually fire, and so pages gated on "open this
        // app" unlock.
        this._windowCreatedId =
            global.display.connect(
                'window-created',
                (display, win) => this._maybeTriggerAppLesson(win)
            );


        // Activities overview opened -- gates desktop-basics.
        this._overviewShowingId =
            Main.overview.connect(
                'showing',
                () => {

                    console.log('Nova: overview showing');

                    this._novaWindow.notifyAction('open-overview');
                }
            );


        // A window was maximized -- gates windows. Watches each
        // window's actual maximized state directly (via Mutter's
        // own maximized-horizontally/vertically properties)
        // rather than the compositor's 'maximize' effects signal,
        // since that one fires around the maximize *animation*
        // and can miss windows that open already at/near full
        // size, or maximize through a path that skips the
        // transition entirely.
        this._maximizeTrackedWindows = new Set();

        this._windowCreatedForMaximizeId =
            global.display.connect(
                'window-created',
                (display, win) => this._trackMaximizeState(win)
            );

        // Also cover windows that already existed before Nova
        // enabled (e.g. after an extension reload).
        global.get_window_actors().forEach(
            actor => this._trackMaximizeState(actor.get_meta_window())
        );


        // Quick Settings opened -- gates top-bar. statusArea
        // entries aren't guaranteed to exist the instant enable()
        // runs, so this is best-effort.
        let quickSettings =
            Main.panel.statusArea.quickSettings;

        console.log(
            `Nova: quickSettings found = ${!!quickSettings}, has menu = ${!!quickSettings?.menu}`
        );

        if (quickSettings?.menu) {

            this._quickSettingsId =
                quickSettings.menu.connect(
                    'open-state-changed',
                    (menu, isOpen) => {

                        console.log(`Nova: quickSettings open-state-changed, isOpen=${isOpen}`);

                        if (isOpen) {
                            this._novaWindow.notifyAction(
                                'open-quick-settings'
                            );
                        }
                    }
                );
        }


        // Covers apps that were *already* running before she
        // reached a gated page -- the window-created watcher
        // only catches freshly opened windows, so without this,
        // "open Files" pages stay locked forever if Files was
        // already open. Re-checked on every left-click of the
        // panel icon, since that's a natural moment she's about
        // to look at a lesson page.
        this._checkAlreadyRunningApps();
    }


    _checkAlreadyRunningApps() {

        let running =
            Shell.AppSystem.get_default().get_running();

        console.log(
            `Nova: checking already-running apps: ${running.map(a => a.get_id()).join(', ')}`
        );

        for (let app of running) {

            let actionId = APP_OPEN_ACTIONS[app.get_id()];

            if (actionId)
                this._novaWindow.notifyAction(actionId);
        }
    }


    _trackMaximizeState(win) {

        if (!win || this._maximizeTrackedWindows.has(win))
            return;


        this._maximizeTrackedWindows.add(win);


        let check = () => {

            if (!this._novaWindow)
                return;


            let maximized =
                win.maximized_horizontally &&
                win.maximized_vertically;

            console.log(
                `Nova: maximize check, horiz=${win.maximized_horizontally}, vert=${win.maximized_vertically}`
            );

            if (maximized)
                this._novaWindow.notifyAction('maximize-window');
        };


        let id1 = win.connect('notify::maximized-horizontally', check);
        let id2 = win.connect('notify::maximized-vertically', check);


        win.connect('unmanaging', () => {

            win.disconnect(id1);
            win.disconnect(id2);

            this._maximizeTrackedWindows.delete(win);
        });


        // Covers a window that's already maximized the moment
        // we start tracking it (e.g. opened maximized from the
        // start, or already existed before Nova was enabled).
        check();
    }


    _maybeTriggerAppLesson(win, attempt = 0) {

        if (attempt === 0) {
            console.log(
                `Nova: window-created, title="${win.get_title?.() ?? '?'}", wm_class="${win.get_wm_class?.() ?? '?'}"`
            );
        }


        let app =
            Shell.WindowTracker.get_default()
                .get_window_app(win);


        if (!app) {

            console.log(`Nova: could not resolve app (attempt=${attempt})`);

            // The window's app association isn't always resolved
            // the instant it's created -- retry a couple more
            // times with increasing delay before giving up.
            if (attempt < 2) {

                GLib.timeout_add(
                    GLib.PRIORITY_DEFAULT,
                    attempt === 0 ? 100 : 800,
                    () => {

                        this._maybeTriggerAppLesson(win, attempt + 1);

                        return GLib.SOURCE_REMOVE;
                    }
                );
            }

            return;
        }


        let appId = app.get_id();

        console.log(
            `Nova: app resolved (attempt=${attempt}): id="${appId}", name="${app.get_name?.() ?? '?'}", title="${win.get_title?.() ?? '?'}", wm_class="${win.get_wm_class?.() ?? '?'}", wm_class_instance="${win.get_wm_class_instance?.() ?? '?'}"`
        );


        // A synthetic "window:N" id means Shell itself couldn't
        // match this window to any installed .desktop file --
        // give it another chance or two in case the title/class
        // just hasn't settled yet, since a fresh window's title
        // is sometimes still the default/blank one for a moment.
        if (appId.startsWith('window:') && attempt < 2) {

            GLib.timeout_add(
                GLib.PRIORITY_DEFAULT,
                800,
                () => {

                    this._maybeTriggerAppLesson(win, attempt + 1);

                    return GLib.SOURCE_REMOVE;
                }
            );

            return;
        }


        let actionId = APP_OPEN_ACTIONS[appId];

        if (actionId)
            this._novaWindow.notifyAction(actionId);


        let lessonId =
            this._novaWindow.getLessonIdForApp(appId);

        if (!lessonId)
            return;


        if (this._novaWindow.hasSeenLesson(lessonId))
            return;


        this._novaWindow.showLesson(lessonId);
    }


    _rebuildTutorialMenu() {

        this._menu.removeAll();


        for (let entry of this._novaWindow.getLessonMenuData()) {

            let item = new PopupMenu.PopupMenuItem(
                `${STATUS_MARKER[entry.status]}  ${entry.title}`
            );


            if (entry.status === 'not-started') {

                // Visually de-emphasized to show it hasn't been
                // reached yet, but still fully clickable -- she
                // should be free to jump ahead if she wants to,
                // not be locked out of anything.
                item.opacity = 140;
            }


            item.connect(
                'activate',
                () => this._novaWindow.showLesson(entry.id)
            );


            this._menu.addMenuItem(item);
        }


        this._menu.addMenuItem(
            new PopupMenu.PopupSeparatorMenuItem()
        );


        let reloadItem = new PopupMenu.PopupMenuItem(
            '🔄 Check for New Lessons'
        );

        reloadItem.connect(
            'activate',
            () => {

                this._novaWindow.reloadLibrary();

                this._rebuildTutorialMenu();
            }
        );

        this._menu.addMenuItem(reloadItem);
    }


    disable() {

        if (this._windowCreatedId) {

            global.display.disconnect(this._windowCreatedId);

            this._windowCreatedId = null;
        }


        if (this._overviewShowingId) {

            Main.overview.disconnect(this._overviewShowingId);

            this._overviewShowingId = null;
        }


        if (this._windowCreatedForMaximizeId) {

            global.display.disconnect(
                this._windowCreatedForMaximizeId
            );

            this._windowCreatedForMaximizeId = null;
        }

        this._maximizeTrackedWindows = null;


        if (this._quickSettingsId) {

            Main.panel.statusArea.quickSettings?.menu
                ?.disconnect(this._quickSettingsId);

            this._quickSettingsId = null;
        }


        this._novaWindow?.destroy();
        this._novaWindow = null;


        if (this._menu) {

            Main.layoutManager.removeChrome(this._menu.actor);

            this._menu.destroy();

            this._menu = null;
            this._menuManager = null;
        }


        this._indicator?.destroy();
        this._indicator = null;


        if (this._stylesheet) {

            let theme = St.ThemeContext
                .get_for_stage(global.stage)
                .get_theme();

            theme.unload_stylesheet(this._stylesheet);

            this._stylesheet = null;
        }
    }
}
