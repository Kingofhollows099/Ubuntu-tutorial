import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';

import { LessonManager } from '../core/LessonManager.js';
import { LessonLibrary } from '../core/LessonLibrary.js';
import { ProgressManager } from '../core/ProgressManager.js';


export class NovaWindow {

    constructor(extensionPath) {

        this._window = new St.BoxLayout({
            vertical: true,
            reactive: true,
	    can_focus: true,
            style_class: 'nova-window',
        });


        this._window.set_width(360);


        this._header = new St.Label({
            text: '🧭 Nova',
            reactive: true,
	    can_focus: true,
            style_class: 'nova-header',
        });


        this._lessonTitle = new St.Label({
            text: '',
            style_class: 'nova-lesson-title',
        });


        this._message = new St.Label({
            text: '',
            style_class: 'nova-message',
        });


        this._message.clutter_text.line_wrap = true;


        // A vertical stack of rows, rather than one long
        // horizontal row -- back+continue share a row, but the
        // advanced/done branch buttons each get a full-width row
        // of their own so their labels never get squeezed when
        // three buttons would otherwise need to fit side by side.
        this._buttonBox = new St.BoxLayout({
            vertical: true,
            style_class: 'nova-button-box',
        });


        this._navRow = new St.BoxLayout({
            style_class: 'nova-button-row',
        });


        this._backButton = new St.Button({
            label: '← Back',
            style_class: 'nova-button-secondary',
            x_expand: true,
        });


        this._continueButton = new St.Button({
            label: 'Continue →',
            style_class: 'nova-button',
            x_expand: true,
        });


        this._navRow.add_child(this._backButton);
        this._navRow.add_child(this._continueButton);


        // Shown instead of Continue on a lesson's final page
        // when that lesson declares an "advancesTo" target
        // (e.g. files-intro -> files-advanced). Each gets its
        // own row so the label has room to breathe.
        this._advancedButton = new St.Button({
            label: 'Learn More →',
            style_class: 'nova-button',
            x_expand: true,
        });

        this._doneButton = new St.Button({
            label: "Let's Move On",
            style_class: 'nova-button-secondary',
            x_expand: true,
        });

        this._advancedButton.hide();
        this._doneButton.hide();


        this._buttonBox.add_child(this._navRow);
        this._buttonBox.add_child(this._advancedButton);
        this._buttonBox.add_child(this._doneButton);


        this._window.add_child(this._header);
        this._window.add_child(this._lessonTitle);
        this._window.add_child(this._message);
        this._window.add_child(this._buttonBox);


        Main.layoutManager.addChrome(
            this._window,
            {
                affectsStruts: false
            }
        );


        this._library = new LessonLibrary(extensionPath);
        this._progress = new ProgressManager();

        this._lesson = new LessonManager(
            this._library,
            this._progress
        );


        this._lesson.loadLesson(
            this._determineStartingLesson()
        );


        this._continueButton.connect(
            'clicked',
            () => {

                if (this._isEndOfLessons) {
                    this._window.hide();
                    return;
                }

                if (this._lesson.nextPage()) {

                    this._updatePage();

                    let autoNext =
                        this._lesson.consumeAutoAdvance();

                    if (autoNext)
                        this.showLesson(autoNext);
                }
            }
        );


        this._backButton.connect(
            'clicked',
            () => {

                if (this._lesson.previousPage()) {
                    this._updatePage();
                }

            }
        );


        this._advancedButton.connect(
            'clicked',
            () => {

                let nextId = this._lesson.getAdvancesTo();

                if (nextId) {

                    // Remember that we branched here from the
                    // current lesson, so that finishing the
                    // advanced version resumes the onboarding
                    // chain from where the *original* lesson
                    // left off, rather than dead-ending (the
                    // advanced lesson itself usually isn't part
                    // of the onboarding queue).
                    this._lesson.registerBranch(
                        nextId,
                        this._lesson.getLessonId()
                    );

                    this.showLesson(nextId);
                }
            }
        );


        this._doneButton.connect(
            'clicked',
            () => {

                // Reuses the same "what comes after this lesson"
                // logic Continue uses at the end of a normal
                // lesson -- if there's a next onboarding lesson,
                // chain into it; otherwise there's nothing left
                // to move on to, so just close.
                if (this._lesson.nextPage()) {

                    this._updatePage();

                    let autoNext =
                        this._lesson.consumeAutoAdvance();

                    if (autoNext)
                        this.showLesson(autoNext);

                } else {

                    this._window.hide();
                }
            }
        );


        this._updatePage();


        // Start visible only while onboarding is still in
        // progress -- once she's finished the whole onboarding
        // queue, popping up on every future login would just be
        // annoying. The tutorial menu is always available
        // regardless via the panel icon's right-click.
        let startVisible =
            this._library.getOnboardingQueue()
                .some(id => !this._progress.isCompleted(id));


        this._window.hide();

        this._center(startVisible);

        this._setupDragging();
    }


    // Picks up wherever onboarding left off: the first
    // incomplete lesson in the queue, or (once everything's
    // done) the last one, so reopening Nova doesn't dump her
    // back at "welcome" forever.
    _determineStartingLesson() {

        let queue = this._library.getOnboardingQueue();

        for (let id of queue) {

            if (!this._progress.isCompleted(id))
                return id;
        }


        return queue[queue.length - 1] ?? 'welcome';
    }


    // Opens a specific lesson by id immediately -- used by the
    // advanced-version branch button, the auto-advance chain,
    // and the tutorial menu.
    showLesson(id) {

        this._lesson.loadLesson(id);

        this._updatePage();

        this._window.show();

        this._raiseToTop();
    }


    // Data for the right-click tutorial menu: every known
    // lesson, onboarding ones first in order, with its current
    // status.
    getLessonMenuData() {

        let queueIds = this._library.getOnboardingQueue();

        let otherIds = this._library.getAllLessons()
            .map(lesson => lesson.id)
            .filter(id => !queueIds.includes(id));


        return [...queueIds, ...otherIds].map(id => {

            let lesson = this._library.getLesson(id);

            return {
                id,
                title: lesson?.title ?? id,
                status: this._progress.getStatus(id),
            };
        });
    }


    // Re-scans the lessons directories -- lets a `git pull` in
    // ~/.local/share/nova/lessons take effect without restarting
    // the extension.
    reloadLibrary() {

        this._library.reload();
    }


    // Used by the app-open watcher in extension.js.
    getLessonIdForApp(appId) {

        return this._library.getLessonIdForApp(appId);
    }


    hasSeenLesson(id) {

        return this._progress.getStatus(id) !== 'not-started';
    }


    // Public entry point for actions detected outside NovaWindow
    // (Activities overview opening, a window being maximized,
    // Quick Settings opening, a specific app being launched --
    // wired up in extension.js). Mirrors how dragging/toggling
    // report themselves internally.
    notifyAction(actionId) {

        if (this._lesson.notifyAction(actionId))
            this._updatePage();
    }


    _updatePage() {

        let page =
            this._lesson.getCurrentPage();


        if (!page)
            return;


        this._lessonTitle.text =
            this._lesson.getLessonTitle();


        this._message.text =
            page.text;


        let progress =
            this._lesson.getProgress();


        let branchTarget =
            this._lesson.isFinalPage()
                ? this._lesson.getAdvancesTo()
                : null;


        this._isEndOfLessons =
            this._lesson.isFinalPage() &&
            !branchTarget &&
            !this._lesson.hasNextOnboardingLesson();


        if (branchTarget) {

            // Final page with an advanced version to offer:
            // swap Continue out for the two branch buttons.
            this._continueButton.hide();
            this._advancedButton.show();
            this._doneButton.show();

            this._setButtonEnabled(this._advancedButton, true);
            this._setButtonEnabled(this._doneButton, true);

        } else {

            this._continueButton.show();
            this._advancedButton.hide();
            this._doneButton.hide();


            let unlocked =
                this._lesson.canAdvance();


            this._continueButton.label =
                this._isEndOfLessons
                    ? `Finish (${progress.current}/${progress.total})`
                    : unlocked
                        ? `Continue → (${progress.current}/${progress.total})`
                        : `🔒 Locked (${progress.current}/${progress.total})`;


            this._setButtonEnabled(
                this._continueButton,
                unlocked
            );
        }


        this._setButtonEnabled(
            this._backButton,
            this._lesson.getPageIndex() > 0
        );
    }


    // Enables/disables a button and keeps its visual state (via
    // the standard ':insensitive' pseudo-class) in sync, rather
    // than just toggling `reactive` and leaving it looking clickable.
    _setButtonEnabled(button, enabled) {

        button.reactive = enabled;
        button.can_focus = enabled;

        if (enabled)
            button.remove_style_pseudo_class('insensitive');
        else
            button.add_style_pseudo_class('insensitive');
    }


    _raiseToTop() {

        // set_child_above_sibling() with a null sibling moves an
        // actor to the very top of its parent's stacking order --
        // the modern replacement for the removed raise_top().
        let parent = this._window.get_parent();

        if (parent)
            parent.set_child_above_sibling(this._window, null);
    }


    _center(startVisible) {

        GLib.idle_add(
            GLib.PRIORITY_DEFAULT_IDLE,
            () => {

                let monitor =
                    Main.layoutManager.primaryMonitor;


                let [, height] =
                    this._window.get_size();


                this._window.set_position(
                    monitor.x +
                        (monitor.width - 360) / 2,

                    monitor.y +
                        (monitor.height - height) / 2
                );

                if (startVisible)
                    this._window.show();
                else
                    this._window.hide();

                return GLib.SOURCE_REMOVE;
            }
        );
    }


    _setupDragging() {

        this._header.connect(
            'button-press-event',
            (actor, event) => {

                if (event.get_button() !== 1)
                    return Clutter.EVENT_PROPAGATE;


                let [pointerX, pointerY] =
                    global.get_pointer();


                let [windowX, windowY] =
                    this._window.get_position();


                this._offsetX =
                    pointerX - windowX;

                this._offsetY =
                    pointerY - windowY;


                this._dragging = true;

                // Tracks whether the pointer actually moved
                // during this press/release cycle, so a plain
                // click on the header isn't mistaken for a drag.
                this._dragMoved = false;


                // Grab the pointer for the duration of the drag.
                // Without this, moving the mouse fast enough to
                // outrun our window's bounds hands the motion
                // events to whatever's underneath instead of us,
                // which is why the drag would "stick" until the
                // pointer came back over the window.
                this._grab =
                    global.stage.grab(this._window);


                // Listen on this._window itself, not global.stage.
                // Once grabbed, events are redirected to the
                // grabbed actor's subtree only -- a listener on
                // the stage (outside that subtree) would never
                // fire, including the release handler that's
                // supposed to end the grab, leaving it stuck.
                this._motionId =
                    this._window.connect(
                        'motion-event',
                        () => {

                            if (!this._dragging)
                                return;


                            let [x, y] =
                                global.get_pointer();


                            let newX =
                                x - this._offsetX;

                            let newY =
                                y - this._offsetY;


                            if (
                                newX !== windowX ||
                                newY !== windowY
                            ) {
                                this._dragMoved = true;
                            }


                            this._window.set_position(
                                newX,
                                newY
                            );
                        }
                    );


                this._releaseId =
                    this._window.connect(
                        'button-release-event',
                        () => {

                            this._dragging = false;


                            if (this._motionId) {

                                this._window.disconnect(
                                    this._motionId
                                );

                                this._motionId = null;
                            }


                            if (this._releaseId) {

                                this._window.disconnect(
                                    this._releaseId
                                );

                                this._releaseId = null;
                            }


                            if (this._grab) {

                                this._grab.dismiss();

                                this._grab = null;
                            }


                            if (this._dragMoved) {

                                this._lesson.notifyAction(
                                    'drag'
                                );

                                this._updatePage();
                            }
                        }
                    );


                return Clutter.EVENT_STOP;
            }
        );
    }


    toggle() {

        if (this._window.visible) {

            this._window.hide();

            // Remember that Nova was hidden via the panel icon,
            // so we can tell when the user completes a full
            // hide-then-show cycle (what the lesson actually
            // asks them to do), not just any single click.
            this._wasHidden = true;

        } else {

            this._window.show();

            this._raiseToTop();


            if (this._wasHidden) {

                this._lesson.notifyAction('toggle');

                this._updatePage();
            }
        }
    }


    destroy() {

        if (this._motionId)
            this._window.disconnect(this._motionId);


        if (this._releaseId)
            this._window.disconnect(this._releaseId);


        if (this._grab) {

            this._grab.dismiss();

            this._grab = null;
        }


        Main.layoutManager.removeChrome(
            this._window
        );


        this._window.destroy();
    }
}
