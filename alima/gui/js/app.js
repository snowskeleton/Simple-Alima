const App = {
    async init() {
        Auth.init();
        Library.init();
        Settings.init();
        Downloads.initQueueToggle();

        document.addEventListener('keydown', (e) => {
            if (e.metaKey && e.key === ',') {
                e.preventDefault();
                const modal = document.getElementById('settings-modal');
                if (modal.classList.contains('hidden')) {
                    Settings.show();
                } else {
                    Settings.hide();
                }
            }
            if (e.key === 'Escape') {
                Settings.hide();
            }
        });

        // Wait for pywebview to be ready
        const waitForApi = () => new Promise(resolve => {
            if (window.pywebview && window.pywebview.api) {
                resolve();
            } else {
                window.addEventListener('pywebviewready', resolve);
            }
        });

        await waitForApi();

        const state = await API.getAuthState();
        document.getElementById('reauth-notice').classList.toggle('hidden', !state.needs_reauth);
        if (state.logged_in && !state.needs_reauth) {
            await this.showScreen('main');
        } else {
            await this.showScreen('login');
        }
    },

    async showScreen(name) {
        document.getElementById('login-screen').classList.add('hidden');
        document.getElementById('main-screen').classList.add('hidden');

        if (name === 'login') {
            document.getElementById('login-screen').classList.remove('hidden');
            Downloads.stopPolling();
            await Auth.populateMarketplaces();
        } else if (name === 'main') {
            document.getElementById('main-screen').classList.remove('hidden');
            await Library.load();
            Downloads.startPolling();

            // If library is empty, auto-refresh
            if (Library.books.length === 0) {
                Library.refresh();
            }
        }
    },

    showLoading(text) {
        document.getElementById('loading-text').textContent = text || 'Loading...';
        document.getElementById('loading-overlay').classList.remove('hidden');
    },

    hideLoading() {
        document.getElementById('loading-overlay').classList.add('hidden');
    },
};

document.addEventListener('DOMContentLoaded', () => App.init());
