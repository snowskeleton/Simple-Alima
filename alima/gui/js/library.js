const Library = {
    books: [],
    filteredBooks: [],
    statuses: {},

    // SVG circular progress ring (Apple-style)
    _ringCircumference: 2 * Math.PI * 13, // radius=13, viewBox 32x32

    progressRing(percent, extraClass) {
        const c = this._ringCircumference;
        const offset = c - (percent / 100) * c;
        const cls = extraClass ? ` ${extraClass}` : '';
        return `<svg class="progress-ring${cls}" viewBox="0 0 32 32">
            <circle class="ring-bg" cx="16" cy="16" r="13"/>
            <circle class="ring-fg" cx="16" cy="16" r="13"
                stroke-dasharray="${c}" stroke-dashoffset="${offset}"/>
        </svg>`;
    },

    async load() {
        const data = await API.getLibrary();
        this.books = data.books || [];
        this.filteredBooks = this.books;
        this.render();
    },

    async refresh() {
        const refreshBtn = document.getElementById('refresh-btn');
        refreshBtn.classList.add('spinning');
        App.showLoading('Refreshing library...');

        try {
            const data = await API.refreshLibrary();
            if (data.error) {
                console.error('Refresh error:', data.error);
            }
            this.books = data.books || [];
            this.applyFilter();
            this.render();
        } finally {
            refreshBtn.classList.remove('spinning');
            App.hideLoading();
        }
    },

    applyFilter() {
        const query = (document.getElementById('search-input').value || '').toLowerCase().trim();
        if (!query) {
            this.filteredBooks = this.books;
        } else {
            this.filteredBooks = this.books.filter(b =>
                (b.title && b.title.toLowerCase().includes(query)) ||
                (b.author && b.author.toLowerCase().includes(query)) ||
                (b.narrator && b.narrator.toLowerCase().includes(query)) ||
                (b.series && b.series.toLowerCase().includes(query))
            );
        }
    },

    render() {
        const list = document.getElementById('library-list');
        const empty = document.getElementById('empty-state');

        if (this.filteredBooks.length === 0) {
            list.classList.add('hidden');
            empty.classList.remove('hidden');
            return;
        }

        empty.classList.add('hidden');
        list.classList.remove('hidden');
        list.innerHTML = '';

        for (const book of this.filteredBooks) {
            list.appendChild(this.createRow(book));
        }
    },

    createRow(book) {
        const row = document.createElement('div');
        row.className = 'book-row';
        row.dataset.asin = book.asin;

        const status = this.statuses[book.asin];

        // Cover
        let coverHtml;
        if (book.cover_url) {
            coverHtml = `<img class="book-cover" src="${book.cover_url}" alt="" loading="lazy" onerror="this.parentElement.innerHTML='<div class=\\'book-cover-placeholder\\'>&#127911;</div>'"/>`;
        } else {
            coverHtml = `<div class="book-cover-placeholder">&#127911;</div>`;
        }

        // Meta line
        const meta = [];
        if (book.narrator) meta.push(book.narrator);
        if (book.runtime_display) meta.push(book.runtime_display);
        if (book.series) {
            let s = book.series;
            if (book.series_position) s += ` #${book.series_position}`;
            meta.push(s);
        }

        row.innerHTML = `
            <div class="book-cover-wrap">${coverHtml}</div>
            <div class="book-info">
                <div class="book-title" title="${this.escapeHtml(book.title)}">${this.escapeHtml(book.title)}</div>
                <div class="book-author">${this.escapeHtml(book.author || '')}</div>
                ${meta.length ? `<div class="book-meta">${this.escapeHtml(meta.join(' \u00b7 '))}</div>` : ''}
            </div>
            <div class="book-status">${this.renderStatus(book.asin, status)}</div>
        `;

        return row;
    },

    _cancelOverlaySvg: `<svg width="14" height="14" viewBox="0 0 14 14" fill="none"><line x1="4" y1="4" x2="10" y2="10" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/><line x1="10" y1="4" x2="4" y2="10" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/></svg>`,

    _wrapRingWithCancel(ringHtml, asin) {
        return `<div class="progress-ring-wrap" onclick="event.stopPropagation();Library.cancelDownload('${asin}')">
            ${ringHtml}
            <div class="cancel-overlay">${this._cancelOverlaySvg}</div>
        </div>`;
    },

    renderStatus(asin, status) {
        if (!status || status.status === 'not_started') {
            return `<div class="book-actions"><button class="btn btn-download" onclick="Library.downloadBook('${asin}')">Download</button></div>`;
        }

        if (status.status === 'queued') {
            return this._wrapRingWithCancel(this.progressRing(0), asin) + `<span class="status-badge status-queued">Queued</span>`;
        }

        if (status.status === 'downloading') {
            const pct = status.progress || 0;
            return this._wrapRingWithCancel(this.progressRing(pct), asin) + `<span class="status-badge status-downloading">${pct}%</span>`;
        }

        if (status.status === 'decrypting') {
            return this._wrapRingWithCancel(this.progressRing(100, 'decrypting'), asin) + `<span class="status-badge status-decrypting">Decrypting</span>`;
        }

        if (status.status === 'done' && status.path) {
            return `<span class="status-badge status-done">Done</span>`
                + `<div class="book-actions"><button class="btn btn-reveal" onclick="Library.revealFile('${status.path.replace(/'/g, "\\'")}')">Show in Finder</button></div>`;
        }

        if (status.status === 'failed') {
            return `<span class="status-badge status-failed" title="${this.escapeHtml(status.error || '')}">Failed</span>`
                + `<div class="book-actions"><button class="btn btn-download" onclick="Library.downloadBook('${asin}')">Retry</button></div>`;
        }

        return '';
    },

    getStatusLabel(status) {
        if (!status) return '';
        const labels = {
            queued: 'Queued',
            downloading: 'Downloading',
            decrypting: 'Decrypting',
            done: 'Done',
            failed: 'Failed',
        };
        return labels[status.status] || '';
    },

    escapeHtml(str) {
        if (!str) return '';
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    },

    _prevStatusTypes: {},

    updateStatuses(statuses) {
        this.statuses = statuses || {};
        for (const [asin, status] of Object.entries(this.statuses)) {
            const row = document.querySelector(`.book-row[data-asin="${asin}"]`);
            if (!row) continue;

            const statusEl = row.querySelector('.book-status');
            const prevType = this._prevStatusTypes[asin];
            const curType = status.status;

            // If still downloading and type hasn't changed, let the animation
            // loop in downloads.js handle progress updates in-place
            if (prevType === 'downloading' && curType === 'downloading') {
                this._prevStatusTypes[asin] = curType;
                continue;
            }

            const newHtml = this.renderStatus(asin, status);
            if (statusEl.innerHTML !== newHtml) {
                statusEl.innerHTML = newHtml;
            }
            this._prevStatusTypes[asin] = curType;
        }
    },

    async cancelDownload(asin) {
        // Immediate visual revert to download button
        const row = document.querySelector(`.book-row[data-asin="${asin}"]`);
        if (row) {
            const statusEl = row.querySelector('.book-status');
            statusEl.innerHTML = this.renderStatus(asin, null);
        }
        await API.cancelDownload(asin);
        Downloads.poll();
    },

    async downloadBook(asin) {
        // Immediate visual feedback
        const row = document.querySelector(`.book-row[data-asin="${asin}"]`);
        if (row) {
            const statusEl = row.querySelector('.book-status');
            statusEl.innerHTML = this._wrapRingWithCancel(this.progressRing(0), asin) + `<span class="status-badge status-queued">Queued</span>`;
        }
        try {
            const result = await API.downloadBook(asin);
            if (result && result.error) {
                console.error('Download error:', result.error);
                if (row) {
                    const statusEl = row.querySelector('.book-status');
                    statusEl.innerHTML = this.renderStatus(asin, { status: 'failed', error: result.error });
                }
            }
        } catch (e) {
            console.error('Download exception:', e);
        }
        // Trigger immediate poll to pick up status from backend
        Downloads.poll();
    },

    revealFile(path) {
        API.revealFile(path);
    },

    init() {
        document.getElementById('search-input').addEventListener('input', () => {
            this.applyFilter();
            this.render();
        });
        document.getElementById('refresh-btn').addEventListener('click', () => this.refresh());
        document.getElementById('download-all-btn').addEventListener('click', async () => {
            await API.downloadAll();
            Downloads.poll();
        });
        document.getElementById('open-folder-btn').addEventListener('click', () => {
            API.openDownloadFolder();
        });
    },
};
