const Auth = {
    async populateMarketplaces() {
        const marketplaces = await API.getMarketplaces();
        const select = document.getElementById('marketplace-select');
        select.innerHTML = '';
        for (const [code, name] of Object.entries(marketplaces)) {
            const opt = document.createElement('option');
            opt.value = code;
            opt.textContent = name;
            select.appendChild(opt);
        }
        // Pre-select saved marketplace
        const settings = await API.getSettings();
        if (settings.marketplace) {
            select.value = settings.marketplace;
        }
    },

    async signIn() {
        const marketplace = document.getElementById('marketplace-select').value;
        const result = await API.getLoginUrl(marketplace);
        if (result && result.url) {
            window.location.href = result.url;
        }
    },

    async signOut() {
        await API.logout();
        App.showScreen('login');
    },

    init() {
        document.getElementById('sign-in-btn').addEventListener('click', () => this.signIn());
    },
};
