// Note: LessonManager no longer reads lesson files directly --
// that's LessonLibrary's job now (it needs to merge lessons from
// two directories, which LessonManager doesn't need to know
// about). LessonManager just tracks *where the user is* within
// whatever lesson is currently loaded.
export class LessonManager {

    constructor(library, progressManager) {

        this._library = library;
        this._progressManager = progressManager;

        this._lesson = null;
        this._page = 0;

        // Set by nextPage() when a lesson is completed for the
        // first time and should auto-chain into the next
        // onboarding lesson. NovaWindow consumes this right
        // after calling nextPage().
        this._pendingAutoAdvance = null;

        // Maps a branch target's lesson id to the lesson id it
        // was branched from (e.g. "files-advanced" -> "files-intro"),
        // set via registerBranch() when the user picks "Advanced
        // Version" on a lesson's final page. This lets finishing
        // the advanced lesson resume onboarding from wherever the
        // *original* lesson would have continued, since the
        // advanced lesson usually isn't part of the onboarding
        // queue itself.
        this._branchOrigins = new Map();
    }


    // See _branchOrigins above.
    registerBranch(targetId, originId) {

        this._branchOrigins.set(targetId, originId);
    }


    _resolveNextOnboardingLesson(id) {

        let origin = this._branchOrigins.get(id);

        return this._library.getNextOnboardingLesson(
            origin ?? id
        );
    }


    loadLesson(id) {

        let lesson = this._library.getLesson(id);

        if (!lesson)
            throw new Error(`Nova: unknown lesson id "${id}"`);


        this._lesson = lesson;

        this._progressManager.markStarted(id);


        let progress =
            this._progressManager.getLessonProgress(id);


        if (progress.completed) {

            // Reopening a finished lesson (via the tutorial menu,
            // or the advanced-version branch) should show it from
            // the beginning, not wherever she happened to leave
            // off on a previous pass through it.
            this._page = 0;

        } else {

            // Still in progress -- resume wherever she left off,
            // rather than restarting at page 0 every time.
            this._page = Math.min(
                progress.currentPage ?? 0,
                this._lesson.pages.length - 1
            );
        }


        this._pendingAutoAdvance = null;
    }


    getCurrentPage() {

        if (!this._lesson)
            return null;


        return this._lesson.pages[this._page];
    }


    getPageIndex() {

        return this._page;
    }


    getLessonId() {

        return this._lesson?.id ?? null;
    }


    getLessonTitle() {

        return this._lesson?.title ?? '';
    }


    isFinalPage() {

        return !!this._lesson &&
            this._page === this._lesson.pages.length - 1;
    }


    // If the current lesson has an "advancesTo" field, its final
    // page should offer a branch choice (advanced version / I'm
    // done for now) instead of a normal Continue button.
    getAdvancesTo() {

        return this._lesson?.advancesTo ?? null;
    }


    hasNextOnboardingLesson() {

        if (!this._lesson)
            return false;


        return !!this._resolveNextOnboardingLesson(
            this._lesson.id
        );
    }


    // Whether Continue should be enabled for the current page:
    // true if the page has no "requires" field, or if that
    // requirement has already been satisfied -- this session
    // or a past one, since completion is persisted.
    canAdvance() {

        let page = this.getCurrentPage();

        if (!page || !page.requires)
            return true;


        return this._progressManager.isRequirementCompleted(
            this._lesson.id,
            this._page
        );
    }


    // Call this whenever the user performs a trackable action
    // (dragging the window, toggling Nova, etc). If it matches
    // the current page's requirement, unlock and persist it.
    // Returns true if it did.
    notifyAction(actionId) {

        let page = this.getCurrentPage();

        if (!page || page.requires !== actionId)
            return false;


        this._progressManager.completeRequirement(
            this._lesson.id,
            this._page
        );

        return true;
    }


    // Returns and clears the lesson id (if any) that should be
    // auto-opened next, following a call to nextPage() that just
    // moved past this lesson's final page.
    consumeAutoAdvance() {

        let id = this._pendingAutoAdvance;

        this._pendingAutoAdvance = null;

        return id;
    }


    nextPage() {

        if (!this.canAdvance())
            return false;


        if (this._page < this._lesson.pages.length - 1) {

            this._page++;

            this._progressManager.setCurrentPage(
                this._lesson.id,
                this._page
            );


            if (this.isFinalPage())
                this._progressManager.markCompleted(this._lesson.id);


            return true;
        }


        // Already on the final page -- "continuing" from here
        // means moving on to whatever comes after this lesson,
        // not paging within it. (If this lesson has an
        // "advancesTo", the UI hides Continue entirely on this
        // page in favor of the branch buttons, so this path is
        // only reachable for lessons that just chain onward.)
        let nextId =
            this._resolveNextOnboardingLesson(this._lesson.id);

        if (nextId) {

            this._pendingAutoAdvance = nextId;

            return true;
        }


        return false;
    }


    previousPage() {

        this._pendingAutoAdvance = null;

        if (this._page > 0) {

            this._page--;

            this._progressManager.setCurrentPage(
                this._lesson.id,
                this._page
            );

            return true;
        }


        return false;
    }


    getProgress() {

        return {
            current: this._page + 1,
            total: this._lesson.pages.length
        };
    }
}
