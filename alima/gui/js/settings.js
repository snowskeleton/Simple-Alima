const Settings = {
    async show() {
        const settings = await API.getSettings();
        document.getElementById('download-path-display').textContent = settings.download_path || 'Not set';
        document.getElementById('marketplace-display').textContent = settings.marketplace || 'us';
        document.getElementById('concurrent-downloads-input').value = settings.concurrent_downloads || 2;
        document.getElementById('settings-modal').classList.remove('hidden');
    },

    hide() {
        document.getElementById('settings-modal').classList.add('hidden');
    },

    async changePath() {
        const result = await API.setDownloadPath(null);
        if (result && !result.cancelled) {
            document.getElementById('download-path-display').textContent = result.path;
        }
    },

    init() {
        document.getElementById('settings-btn').addEventListener('click', () => this.show());
        document.getElementById('close-settings-btn').addEventListener('click', () => this.hide());
        document.getElementById('change-path-btn').addEventListener('click', () => this.changePath());
        document.getElementById('sign-out-btn').addEventListener('click', async () => {
            this.hide();
            await Auth.signOut();
        });

        document.getElementById('concurrent-downloads-input').addEventListener('change', (e) => {
            const val = parseInt(e.target.value, 10);
            if (val >= 1 && val <= 16) {
                API.setConcurrentDownloads(val);
            }
        });

        // Close modal on backdrop click
        document.querySelector('#settings-modal .modal-backdrop').addEventListener('click', () => this.hide());
    },
};
