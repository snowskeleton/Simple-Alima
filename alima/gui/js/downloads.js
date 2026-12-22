const Downloads = {
    _pollInterval: null,
    _progressState: {},  // asin -> {current, target, rate, lastPollTime, pollCount}
    _animFrameId: null,

    startPolling() {
        if (this._pollInterval) return;
        this._pollInterval = setInterval(() => this.poll(), 2000);
        this.poll(); // immediate first poll
        this._startAnimationLoop();
    },

    stopPolling() {
        if (this._pollInterval) {
            clearInterval(this._pollInterval);
            this._pollInterval = null;
        }
        if (this._animFrameId) {
            cancelAnimationFrame(this._animFrameId);
            this._animFrameId = null;
        }
    },

    async poll() {
        try {
            const statuses = await API.getDownloadStatuses();
            this._updateProgressTargets(statuses);
            Library.updateStatuses(statuses);
            this._updateQueueUI(statuses);
        } catch (e) {
            // ignore polling errors
        }
    },

    _updateProgressTargets(statuses) {
        const now = performance.now();
        for (const [asin, status] of Object.entries(statuses)) {
            if (status.status !== 'downloading') {
                delete this._progressState[asin];
                continue;
            }

            const serverPct = status.progress || 0;
            let state = this._progressState[asin];

            if (!state) {
                // First poll for this asin
                this._progressState[asin] = {
                    current: 0,
                    target: serverPct,
                    rate: 0,
                    lastPollTime: now,
                    pollCount: 1,
                    lastServerPct: serverPct,
                };
                continue;
            }

            state.pollCount++;
            const dt = (now - state.lastPollTime) / 1000; // seconds since last poll

            if (state.pollCount === 2) {
                // Second poll: jump to server value
                state.current = serverPct;
                state.target = serverPct;
                state.rate = 0;
            } else if (state.pollCount >= 3 && dt > 0) {
                // Third+ poll: compute rate and interpolate
                const dpct = serverPct - state.lastServerPct;
                if (dpct > 0) {
                    state.rate = dpct / dt; // percent per second
                }
                state.target = serverPct;

                // Snap back if server is >2% behind our predicted position
                if (state.current > serverPct + 2) {
                    state.current = serverPct;
                }
            }

            // Never go backwards
            if (serverPct > state.current) {
                state.current = Math.max(state.current, serverPct - 2);
            }

            state.lastServerPct = serverPct;
            state.lastPollTime = now;
        }

        // Clean up states for ASINs no longer in statuses
        for (const asin of Object.keys(this._progressState)) {
            if (!statuses[asin] || statuses[asin].status !== 'downloading') {
                delete this._progressState[asin];
            }
        }
    },

    _startAnimationLoop() {
        const tick = () => {
            this._animFrameId = requestAnimationFrame(tick);
            this._interpolateProgress();
        };
        this._animFrameId = requestAnimationFrame(tick);
    },

    _interpolateProgress() {
        const now = performance.now();
        const circumference = Library._ringCircumference;

        for (const [asin, state] of Object.entries(this._progressState)) {
            if (state.pollCount < 3 || state.rate <= 0) continue;

            // Estimate current position based on rate
            const dt = (now - state.lastPollTime) / 1000;
            let estimated = state.target + state.rate * dt;

            // Cap at 99%
            estimated = Math.min(estimated, 99);

            // Never go backwards
            if (estimated < state.current) continue;

            state.current = estimated;

            // Update DOM directly
            const row = document.querySelector(`.book-row[data-asin="${asin}"]`);
            if (!row) continue;

            const ringFg = row.querySelector('.ring-fg');
            if (ringFg) {
                const offset = circumference - (state.current / 100) * circumference;
                ringFg.setAttribute('stroke-dashoffset', offset);
            }

            const badge = row.querySelector('.status-badge.status-downloading');
            if (badge) {
                badge.textContent = Math.floor(state.current) + '%';
            }
        }
    },

    _updateQueueUI(statuses) {
        const activeStatuses = ['queued', 'downloading', 'decrypting'];
        const activeItems = Object.entries(statuses).filter(
            ([, s]) => activeStatuses.includes(s.status)
        );

        const queueBtn = document.getElementById('queue-btn');
        const badge = document.getElementById('queue-badge');
        const dropdown = document.getElementById('queue-dropdown');

        if (!queueBtn) return;

        if (activeItems.length === 0) {
            queueBtn.classList.add('hidden');
            dropdown.classList.add('hidden');
            return;
        }

        queueBtn.classList.remove('hidden');
        badge.textContent = activeItems.length;

        // Build dropdown contents
        const list = dropdown.querySelector('.queue-list');
        if (!list) return;
        list.innerHTML = '';

        for (const [asin, status] of activeItems) {
            const book = Library.books.find(b => b.asin === asin);
            const title = book ? book.title : asin;
            const item = document.createElement('div');
            item.className = 'queue-item';

            let statusText = status.status.charAt(0).toUpperCase() + status.status.slice(1);
            if (status.status === 'downloading') {
                const pState = this._progressState[asin];
                const pct = pState ? Math.floor(pState.current) : (status.progress || 0);
                statusText = pct + '%';
            }

            item.innerHTML = `
                <span class="queue-item-title">${Library.escapeHtml(title)}</span>
                <span class="queue-item-status status-${status.status}">${statusText}</span>
                <button class="queue-item-cancel" data-asin="${asin}" title="Cancel">&times;</button>
            `;
            item.querySelector('.queue-item-cancel').addEventListener('click', (e) => {
                e.stopPropagation();
                Library.cancelDownload(asin);
            });
            list.appendChild(item);
        }

        // Cancel All footer
        const existingFooter = dropdown.querySelector('.queue-footer');
        if (existingFooter) existingFooter.remove();

        if (activeItems.length > 1) {
            const footer = document.createElement('div');
            footer.className = 'queue-footer';
            footer.innerHTML = `<button class="queue-cancel-all">Cancel All</button>`;
            footer.querySelector('.queue-cancel-all').addEventListener('click', async (e) => {
                e.stopPropagation();
                // Immediately revert all active rows in library UI
                for (const [a] of activeItems) {
                    const row = document.querySelector(`.book-row[data-asin="${a}"]`);
                    if (row) {
                        row.querySelector('.book-status').innerHTML = Library.renderStatus(a, null);
                    }
                }
                await API.cancelAllDownloads();
                Downloads.poll();
            });
            dropdown.appendChild(footer);
        }
    },

    initQueueToggle() {
        const queueBtn = document.getElementById('queue-btn');
        const dropdown = document.getElementById('queue-dropdown');
        if (!queueBtn || !dropdown) return;

        queueBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            dropdown.classList.toggle('hidden');
        });

        document.addEventListener('click', () => {
            dropdown.classList.add('hidden');
        });

        dropdown.addEventListener('click', (e) => {
            e.stopPropagation();
        });
    },
};
