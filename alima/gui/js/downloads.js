const Downloads = {
    _pollInterval: null,

    startPolling() {
        if (this._pollInterval) return;
        this._pollInterval = setInterval(() => this.poll(), 2000);
        this.poll(); // immediate first poll
    },

    stopPolling() {
        if (this._pollInterval) {
            clearInterval(this._pollInterval);
            this._pollInterval = null;
        }
    },

    async poll() {
        try {
            const statuses = await API.getDownloadStatuses();
            Library.updateStatuses(statuses);
        } catch (e) {
            // ignore polling errors
        }
    },
};
