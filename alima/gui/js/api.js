// Bridge to pywebview Python API
const API = {
    _ready: false,
    _queue: [],

    init() {
        window.addEventListener('pywebviewready', () => {
            this._ready = true;
            this._queue.forEach(fn => fn());
            this._queue = [];
        });
    },

    _call(method, ...args) {
        return new Promise((resolve, reject) => {
            const doCall = () => {
                if (!window.pywebview || !window.pywebview.api) {
                    reject(new Error('pywebview API not available'));
                    return;
                }
                const fn = window.pywebview.api[method];
                if (!fn) {
                    reject(new Error(`API method "${method}" not found`));
                    return;
                }
                fn(...args).then(resolve).catch(reject);
            };

            if (this._ready) {
                doCall();
            } else {
                this._queue.push(doCall);
            }
        });
    },

    getAuthState()              { return this._call('get_auth_state'); },
    getMarketplaces()           { return this._call('get_marketplaces'); },
    getLoginUrl(marketplace)    { return this._call('get_login_url', marketplace); },
    completeLogin(redirectUrl)  { return this._call('complete_login', redirectUrl); },
    logout()                    { return this._call('logout'); },
    getSettings()               { return this._call('get_settings'); },
    setDownloadPath(path)       { return this._call('set_download_path', path); },
    getLibrary()                { return this._call('get_library'); },
    refreshLibrary()            { return this._call('refresh_library'); },
    downloadBook(asin)          { return this._call('download_book', asin); },
    downloadAll()               { return this._call('download_all'); },
    getDownloadStatuses()       { return this._call('get_download_statuses'); },
    cancelDownload(asin)        { return this._call('cancel_download', asin); },
    cancelAllDownloads()        { return this._call('cancel_all_downloads'); },
    setConcurrentDownloads(n)   { return this._call('set_concurrent_downloads', n); },
    revealFile(path)            { return this._call('reveal_file', path); },
    openDownloadFolder()        { return this._call('open_download_folder'); },
};

API.init();
