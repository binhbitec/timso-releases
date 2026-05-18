        // Set current year for footer
        document.getElementById('current-year').textContent = new Date().getFullYear();

        // Lắng nghe sự kiện click pattern-remove delegated
        document.addEventListener('click', function (e) {
            if (e.target.closest('.pattern-remove')) {
                const index = parseInt(e.target.closest('.pattern-remove').dataset.index);
                removePattern(index);
            }
        });

        // ===== License Validation =====
        let currentMachineId = '';
        let currentExpiry = null;
        let trialInterval = null;
        let isLicenseValid = false;
        let isTrialExpired = false;

        const LICENSE_ICON_KEY = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4"></path></svg>';
        const LICENSE_ICON_SHIELD = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path><path d="M9 12l2 2 4-4"></path></svg>';

        function updateLicenseBadge(state) {
            // state: 'valid' | 'trial' | 'expired'
            const badge = document.getElementById('license-badge');
            const text = document.getElementById('license-badge-text');
            const iconHolder = document.getElementById('license-badge-icon');
            badge.classList.remove('valid', 'expired');
            if (state === 'valid') {
                badge.classList.add('valid');
                text.textContent = 'Bản quyền hợp lệ';
                if (iconHolder) iconHolder.outerHTML = LICENSE_ICON_SHIELD.replace('<svg ', '<svg id="license-badge-icon" ');
            } else {
                if (state === 'expired') badge.classList.add('expired');
                text.textContent = 'Nhập License Key';
                if (iconHolder) iconHolder.outerHTML = LICENSE_ICON_KEY.replace('<svg ', '<svg id="license-badge-icon" ');
            }
            badge.style.display = 'inline-flex';
        }

        function onLicenseBadgeClick() {
            if (isLicenseValid) {
                showLicenseInfo();
            } else {
                openLicenseOverlay();
            }
        }

        function openLicenseOverlay() {
            document.getElementById('license-error').textContent = '';
            document.getElementById('license-overlay').style.display = 'flex';
        }

        function closeLicenseOverlay() {
            document.getElementById('license-overlay').style.display = 'none';
        }

        function startTrialCountdown(secondsLeft) {
            if (trialInterval) clearInterval(trialInterval);
            let left = Math.floor(secondsLeft);
            const watermark = document.getElementById('trial-watermark');
            watermark.classList.remove('expired');
            watermark.querySelector('span').innerHTML = 'Dùng thử: <span class="countdown" id="trial-countdown">03:00</span>';

            const updateUI = () => {
                if (left <= 0) {
                    clearInterval(trialInterval);
                    isTrialExpired = true;
                    watermark.classList.add('expired');
                    watermark.querySelector('span').innerHTML = '⛔ Hết dùng thử — Tắt và mở lại để tiếp tục';
                    watermark.style.display = 'flex';
                    updateLicenseBadge('expired');
                    showToast("Đã hết thời gian dùng thử (3 phút). Tắt và mở lại phần mềm để dùng tiếp 3 phút nữa, hoặc nhập License Key để dùng không giới hạn. Bạn vẫn có thể tải kết quả đã thu thập.", "error", 8000);
                    return;
                }
                const m = Math.floor(left / 60).toString().padStart(2, '0');
                const s = (left % 60).toString().padStart(2, '0');
                const cd = document.getElementById('trial-countdown');
                if (cd) cd.textContent = `${m}:${s}`;
                left--;
            };

            updateUI();
            trialInterval = setInterval(updateUI, 1000);
        }

        async function checkLicense() {
            try {
                const res = await fetch('/api/license/status');
                const data = await res.json();
                currentMachineId = data.machineId;
                document.getElementById('license-machine-id').textContent = currentMachineId;

                if (data.valid) {
                    isLicenseValid = true;
                    isTrialExpired = false;
                    closeLicenseOverlay();
                    updateLicenseBadge('valid');
                    document.getElementById('trial-watermark').style.display = 'none';
                    if (trialInterval) clearInterval(trialInterval);

                    currentExpiry = data.expiryDate;
                    if (data.warning) {
                        showToast(data.warning, 'warning');
                    }
                } else {
                    isLicenseValid = false;
                    if (data.trialTimeLeft > 0) {
                        isTrialExpired = false;
                        document.getElementById('trial-watermark').style.display = 'flex';
                        updateLicenseBadge('trial');
                        startTrialCountdown(data.trialTimeLeft);
                    } else {
                        isTrialExpired = true;
                        const watermark = document.getElementById('trial-watermark');
                        watermark.classList.add('expired');
                        watermark.querySelector('span').innerHTML = '⛔ Hết dùng thử — Tắt và mở lại để tiếp tục';
                        watermark.style.display = 'flex';
                        updateLicenseBadge('expired');
                    }
                }
            } catch (err) {
                console.error("Lỗi kiểm tra license:", err);
                updateLicenseBadge('trial');
            }
        }

        async function activateLicense() {
            const key = document.getElementById('license-input').value.trim();
            if (!key) {
                document.getElementById('license-error').textContent = "Vui lòng nhập License Key.";
                return;
            }
            const btn = document.getElementById('btn-activate-license');
            btn.disabled = true;
            btn.innerHTML = '<span>Đang xác thực...</span>';
            document.getElementById('license-error').textContent = '';

            try {
                const res = await fetch('/api/license/activate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ key: key })
                });
                const data = await res.json();
                if (data.success) {
                    showToast("Kích hoạt thành công!", 'success');
                    setTimeout(() => window.location.reload(), 1000);
                } else {
                    document.getElementById('license-error').textContent = data.error || "Key không hợp lệ.";
                }
            } catch (err) {
                document.getElementById('license-error').textContent = "Lỗi kết nối. Vui lòng thử lại.";
            } finally {
                btn.disabled = false;
                btn.innerHTML = '<span>Kích Hoạt Ngay</span>';
            }
        }

        async function deactivateLicense() {
            const ok = await confirmAction({
                title: 'Huỷ kích hoạt bản quyền?',
                message: 'Bạn có chắc chắn muốn huỷ kích hoạt bản quyền trên máy này?',
                okLabel: 'Huỷ kích hoạt',
            });
            if (!ok) return;
            try {
                const res = await fetch('/api/license/deactivate', { method: 'POST' });
                const data = await res.json();
                if (data.success) {
                    showToast('Đã huỷ kích hoạt bản quyền', 'success');
                    setTimeout(() => window.location.reload(), 800);
                } else {
                    showToast('Lỗi: ' + (data.error || 'không xác định'), 'error');
                }
            } catch (err) {
                showToast('Lỗi kết nối', 'error');
            }
        }

        function showLicenseInfo() {
            let msg = "Bản quyền hợp lệ.\n";
            if (currentExpiry) {
                const d = new Date(currentExpiry);
                msg += `Ngày hết hạn: ${d.toLocaleDateString('vi-VN')}\n`;
            }
            msg += `Mã máy: ${currentMachineId}\n\nBạn có muốn Hủy Kích Hoạt để chuyển sang máy khác không?`;

            if (confirm(msg)) {
                deactivateLicense();
            }
        }

        function copyMachineId(el) {
            navigator.clipboard.writeText(el.innerText).then(() => {
                showToast("Đã copy Mã máy!", "info");
            });
        }

        // Add checkLicense to onload
        document.addEventListener("DOMContentLoaded", () => {
            checkLicense();
            // Chậm 1s để không cản trở UI khởi động
            setTimeout(checkForUpdate, 1000);
        });

        // ============== UPDATE CHECKER ==============
        let _updateInfo = null;
        let _updatePollTimer = null;

        async function checkForUpdate() {
            try {
                const res = await fetch('/api/update/check');
                if (!res.ok) return;
                const info = await res.json();
                if (!info || !info.available) return;
                _updateInfo = info;
                showUpdateDialog(info);
            } catch (e) {
                console.warn('checkForUpdate failed', e);
            }
        }

        function escapeHtml(s) {
            return String(s)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        function renderInlineMarkdown(text) {
            // Đã được escape trước. Áp dụng inline: code, bold, italic, link
            let out = text;
            // inline code `code`
            out = out.replace(/`([^`]+)`/g, (_m, c) => `<code>${c}</code>`);
            // bold **text**
            out = out.replace(/\*\*([^*]+)\*\*/g, (_m, c) => `<strong>${c}</strong>`);
            // italic *text* (tránh xung đột với bold đã thay)
            out = out.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, (_m, p, c) => `${p}<em>${c}</em>`);
            // link [text](url)
            out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_m, t, u) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${t}</a>`);
            return out;
        }

        function renderMarkdown(md) {
            const lines = String(md).replace(/\r\n?/g, '\n').split('\n');
            const html = [];
            let inList = false;
            const closeList = () => { if (inList) { html.push('</ul>'); inList = false; } };

            for (let raw of lines) {
                const line = escapeHtml(raw);
                const trimmed = line.trim();
                if (!trimmed) { closeList(); continue; }

                let m;
                if ((m = trimmed.match(/^######\s+(.*)$/))) { closeList(); html.push(`<h6>${renderInlineMarkdown(m[1])}</h6>`); }
                else if ((m = trimmed.match(/^#####\s+(.*)$/))) { closeList(); html.push(`<h5>${renderInlineMarkdown(m[1])}</h5>`); }
                else if ((m = trimmed.match(/^####\s+(.*)$/))) { closeList(); html.push(`<h4>${renderInlineMarkdown(m[1])}</h4>`); }
                else if ((m = trimmed.match(/^###\s+(.*)$/))) { closeList(); html.push(`<h4>${renderInlineMarkdown(m[1])}</h4>`); }
                else if ((m = trimmed.match(/^##\s+(.*)$/))) { closeList(); html.push(`<h3>${renderInlineMarkdown(m[1])}</h3>`); }
                else if ((m = trimmed.match(/^#\s+(.*)$/))) { closeList(); html.push(`<h3>${renderInlineMarkdown(m[1])}</h3>`); }
                else if ((m = trimmed.match(/^[-*+]\s+(.*)$/))) {
                    if (!inList) { html.push('<ul>'); inList = true; }
                    html.push(`<li>${renderInlineMarkdown(m[1])}</li>`);
                }
                else { closeList(); html.push(`<p>${renderInlineMarkdown(trimmed)}</p>`); }
            }
            closeList();
            return html.join('');
        }

        function showUpdateDialog(info) {
            document.getElementById('update-current').textContent = info.current || '—';
            document.getElementById('update-latest').textContent = info.latest || '—';
            const notesEl = document.getElementById('update-notes');
            const notes = (info.notes || '').trim();
            if (notes) {
                notesEl.innerHTML = renderMarkdown(notes);
            } else {
                notesEl.textContent = 'Không có ghi chú phát hành.';
            }
            document.getElementById('update-overlay').classList.add('show');
            document.getElementById('update-overlay').classList.remove('installing');
            document.getElementById('update-progress').classList.remove('show');
            const primary = document.getElementById('update-btn-primary');
            primary.disabled = false;
            primary.textContent = 'Tải về và cài đặt';
            primary.onclick = startUpdate;
            document.getElementById('update-btn-close').style.display = '';
        }

        function closeUpdateDialog() {
            // Không cho đóng khi đang tải / đang cài
            const overlay = document.getElementById('update-overlay');
            if (overlay.classList.contains('installing')) return;
            const btn = document.getElementById('update-btn-primary');
            if (btn.disabled && btn.textContent.includes('Đang')) return;
            overlay.classList.remove('show');
            if (_updatePollTimer) { clearInterval(_updatePollTimer); _updatePollTimer = null; }
        }

        async function startUpdate() {
            if (!_updateInfo || !_updateInfo.asset_url) {
                showToast('Không tìm thấy file cài đặt cho hệ điều hành này.', 'error');
                return;
            }
            const btn = document.getElementById('update-btn-primary');
            btn.disabled = true;
            btn.textContent = 'Đang tải…';
            document.getElementById('update-progress').classList.add('show');

            try {
                const res = await fetch('/api/update/start', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        asset_url: _updateInfo.asset_url,
                        asset_name: _updateInfo.asset_name,
                        auto_install: true,
                    }),
                });
                const json = await res.json();
                if (!res.ok || !json.success) {
                    showToast(json.error || 'Không thể bắt đầu tải.', 'error');
                    btn.disabled = false;
                    btn.textContent = 'Thử lại';
                    return;
                }
            } catch (e) {
                showToast('Lỗi kết nối khi bắt đầu tải.', 'error');
                btn.disabled = false;
                btn.textContent = 'Thử lại';
                return;
            }

            // Poll progress
            if (_updatePollTimer) clearInterval(_updatePollTimer);
            _updatePollTimer = setInterval(pollUpdateProgress, 500);
        }

        function enterInstallingMode() {
            // Vào pha cài đặt: chặn đóng dialog, đổi UI sang trạng thái "đang cài".
            const overlay = document.getElementById('update-overlay');
            overlay.classList.add('installing');
            document.getElementById('update-btn-close').style.display = 'none';
            const primary = document.getElementById('update-btn-primary');
            primary.disabled = true;
            primary.textContent = 'Đang cài đặt…';
        }

        function enterFallbackMode(message) {
            // Auto-install fail → cho user mở installer thủ công.
            const overlay = document.getElementById('update-overlay');
            overlay.classList.remove('installing');
            document.getElementById('update-btn-close').style.display = '';
            const primary = document.getElementById('update-btn-primary');
            primary.disabled = false;
            primary.textContent = 'Mở installer thủ công';
            primary.onclick = launchManualUpdate;
            const label = document.getElementById('update-progress-label');
            label.textContent = message || 'Tự động cài đặt thất bại — bạn có thể mở installer thủ công.';
        }

        async function pollUpdateProgress() {
            try {
                const res = await fetch('/api/update/progress');
                if (!res.ok) return;
                const p = await res.json();
                const fill = document.getElementById('update-progress-fill');
                const label = document.getElementById('update-progress-label');
                const pct = document.getElementById('update-progress-percent');

                if (p.status === 'downloading') {
                    fill.style.width = (p.percent || 0) + '%';
                    pct.textContent = (p.percent || 0) + '%';
                    label.textContent = p.message || 'Đang tải…';
                } else if (p.status === 'installing') {
                    fill.style.width = '100%';
                    pct.textContent = '100%';
                    label.textContent = p.message || 'Đang cài đặt phiên bản mới — vui lòng không tắt cửa sổ…';
                    enterInstallingMode();
                } else if (p.status === 'done') {
                    // Chỉ xảy ra với flow thủ công (auto_install=false)
                    clearInterval(_updatePollTimer); _updatePollTimer = null;
                    fill.style.width = '100%';
                    pct.textContent = '100%';
                    label.textContent = p.message || 'Đã mở installer.';
                } else if (p.status === 'error') {
                    clearInterval(_updatePollTimer); _updatePollTimer = null;
                    showToast(p.message || 'Lỗi cập nhật', 'error');
                    enterFallbackMode(p.message);
                }
            } catch (e) { /* ignore transient errors */ }
        }

        async function launchManualUpdate() {
            const primary = document.getElementById('update-btn-primary');
            primary.disabled = true;
            primary.textContent = 'Đang mở…';
            try {
                const res = await fetch('/api/update/launch-manual', { method: 'POST' });
                const json = await res.json();
                if (!res.ok || !json.success) {
                    showToast(json.error || 'Không mở được installer.', 'error');
                    primary.disabled = false;
                    primary.textContent = 'Thử lại';
                    return;
                }
                showToast('Đã mở installer. Làm theo hướng dẫn để hoàn tất.', 'info');
                primary.textContent = 'Đã mở installer';
            } catch (e) {
                showToast('Lỗi kết nối.', 'error');
                primary.disabled = false;
                primary.textContent = 'Thử lại';
            }
        }

        // ============== UTILITY FUNCTIONS ==============

        // Toast notification system (replaces alert())
        function showToast(message, type = 'info', duration = 3500) {
            const container = document.getElementById('toastContainer');
            const toast = document.createElement('div');
            const icons = { success: '✅', error: '❌', info: 'ℹ️' };
            toast.className = `toast toast-${type}`;
            toast.innerHTML = `<span>${icons[type] || ''}</span><span>${message}</span>`;
            container.appendChild(toast);
            setTimeout(() => {
                toast.classList.add('toast-out');
                toast.addEventListener('animationend', () => toast.remove());
            }, duration);
        }

        // Button loading state helpers
        function setButtonLoading(btn) {
            btn.classList.add('btn-loading');
            btn.disabled = true;
        }
        function clearButtonLoading(btn) {
            btn.classList.remove('btn-loading');
        }

        // Show/hide helper (replaces inline style.display)
        function setVisible(el, shown) {
            if (!el) return;
            el.classList.toggle('hidden', !shown);
        }

        // Reset file <input> so re-selecting the same file triggers change event
        function resetFileInput(inputEl) {
            if (inputEl) inputEl.value = '';
        }

        // Truly incremental log rendering — append only new entries using log_sequence
        const LOG_RENDER_CAP = 250;
        let lastCrawlLogSeq = -1;
        let lastCheckLogSeq = -1;

        function _buildLogFragment(logs) {
            const frag = document.createDocumentFragment();
            for (const log of logs) {
                const entry = document.createElement('div');
                entry.className = 'log-entry';
                entry.textContent = log;
                frag.appendChild(entry);
            }
            return frag;
        }

        function renderLogsIncremental(container, logs, lastSeq, newSeq) {
            if (!logs) return lastSeq;
            if (newSeq === lastSeq && container.childElementCount === logs.length) return lastSeq;

            const needsRebuild = newSeq < lastSeq || lastSeq < 0 || container.childElementCount === 0;
            if (needsRebuild) {
                container.textContent = '';
                container.appendChild(_buildLogFragment(logs));
            } else {
                const appendCount = Math.min(logs.length, newSeq - lastSeq);
                if (appendCount > 0) {
                    container.appendChild(_buildLogFragment(logs.slice(-appendCount)));
                    while (container.childElementCount > LOG_RENDER_CAP) {
                        container.removeChild(container.firstChild);
                    }
                }
            }
            container.scrollTop = container.scrollHeight;
            return newSeq;
        }

        // Update ARIA progressbar
        function updateProgressBar(barId, percent) {
            const bar = document.getElementById(barId);
            if (bar) bar.setAttribute('aria-valuenow', percent);
        }

        // ============== STATE ==============
        let patterns = [];
        let selectedPrefixes = ['082'];
        let isRunning = false;
        let startTime = null;
        let statusInterval = null;
        let elapsedInterval = null;
        let currentSource = 'simthanglong';

        // ============== PRESET DATA (embedded từ 5 CSV mẫu) ==============
        const PRESETS = {
            'patterns-1': [
                '*11', '*13', '*15', '*19', '*22', '*27', '*28', '*31', '*33', '*35',
                '*39', '*41', '*43', '*45', '*49', '*52', '*53', '*54', '*57', '*68',
                '*82', '*85', '*86', '*87', '*88', '*91', '*93', '*95', '*99'
            ],
            'patterns-2': [
                '*1145', '*1331', '*1341', '*1354', '*1382', '*1513', '*1541', '*1543', '*1553', '*1953',
                '*2741', '*2831', '*3111', '*3115', '*3145', '*3186', '*3349', '*3511', '*3549', '*3593',
                '*4349', '*4393', '*4531', '*4593', '*4913', '*4986', '*4987', '*5213', '*5315', '*5353',
                '*5491', '*5493', '*5593', '*5813', '*6143', '*6154', '*6331', '*6931', '*7135', '*8143',
                '*8213', '*8527', '*8641', '*8731', '*8813', '*8913', '*8941', '*9133', '*9182', '*9349',
                '*9353', '*9391', '*9582', '*9915', '*9943', '*1135', '*1141', '*1153', '*1193', '*1313',
                '*1915', '*1949', '*2786', '*3141', '*3543', '*3943', '*3953', '*4149', '*4343', '*4511',
                '*4541', '*5391', '*5786', '*6943', '*8131', '*9135', '*9153', '*9315', '*9343', '*9941',
                '*1131', '*1931', '*3553', '*3941', '*4193', '*4341', '*4931', '*5341', '*5411', '*5441',
                '*6831', '*9393', '*1941', '*3541', '*4143', '*4153', '*4941', '*5431', '*8531', '*9141',
                '*9913', '*1319', '*3191', '*3591', '*5231', '*9313', '*9341', '*9931', '*1311', '*1353',
                '*3935', '*4141', '*5311', '*1531', '*5419', '*9531', '*1391', '*4191', '*3513', '*3153',
                '*9131', '*4131', '*3131', '*3931'
            ],
            'prefix-mobi': ['076', '078', '089', '077', '093'],
            'prefix-viettel': ['0968', '0982', '0985', '0986', '0987', '0988', '0868'],
            'prefix-vina': ['091', '094', '088', '085', '084', '083', '082', '081']
        };

        const VINA_PRESETS = {
            'vina-tratruoc': {
                patternKey: 'patterns-1',
                prefixes: ['094', '088', '081', '082', '083', '084', '085'],
                planTraTruoc: true,
                planTraSau: false,
                label: 'Trả trước'
            },
            'vina-trasau': {
                patternKey: 'patterns-1',
                prefixes: ['091'],
                planTraTruoc: false,
                planTraSau: true,
                label: 'Trả sau'
            }
        };

        const PRESET_LABEL = {
            'patterns-1': 'Đuôi số 1',
            'patterns-2': 'Đuôi số 2',
            'prefix-mobi': 'Mobi',
            'prefix-viettel': 'Viettel',
            'prefix-vina': 'Vinaphone'
        };

        // Get API base URL based on source
        function getApiBase() {
            return '';
        }

        // ============== DOM ELEMENTS ==============
        const uploadZone = document.getElementById('uploadZone');
        const fileInput = document.getElementById('fileInput');
        const patternsContainer = document.getElementById('patternsContainer');
        const patternsPreview = document.getElementById('patternsPreview');
        const patternCount = document.getElementById('patternCount');
        const prefixSelector = document.getElementById('prefixSelector');
        const prefixContainer = document.getElementById('prefixContainer');
        const simthanglongPrefixContainer = document.getElementById('simthanglongPrefixContainer');
        const simthanglongPrefixInput = document.getElementById('simthanglongPrefixInput');
        const simUploadZone = document.getElementById('simUploadZone');
        const simFileInput = document.getElementById('simFileInput');
        const startBtn = document.getElementById('startBtn');
        const downloadBtn = document.getElementById('downloadBtn');
        const clearBtn = document.getElementById('clearBtn');
        const stopBtn = document.getElementById('stopBtn');
        const statusBadge = document.getElementById('statusBadge');
        const progressFill = document.getElementById('progressFill');
        const progressText = document.getElementById('progressText');
        const currentPattern = document.getElementById('currentPattern');
        const foundCount = document.getElementById('foundCount');
        const progressPercent = document.getElementById('progressPercent');
        const elapsed = document.getElementById('elapsed');
        const logContainer = document.getElementById('logContainer');
        const manualPatternInput = document.getElementById('manualPatternInput');
        const addPatternBtn = document.getElementById('addPatternBtn');
        const sourceSelector = document.getElementById('sourceSelector');

        // ============== SOURCE SELECTOR ==============
        sourceSelector.addEventListener('change', (e) => {
            currentSource = e.target.value;
            const isVina = currentSource === 'vinaphone';
            const isStl = currentSource === 'simthanglong';
            setVisible(prefixContainer, isVina);
            setVisible(simthanglongPrefixContainer, isStl);
            addLog(`📱 Nguồn: ${currentSource.charAt(0).toUpperCase() + currentSource.slice(1)}`);
        });

        // ============== FILE UPLOAD (CRAWL TAB) ==============
        uploadZone.addEventListener('click', () => fileInput.click());
        uploadZone.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); } });
        uploadZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadZone.style.borderColor = 'var(--primary)';
        });
        uploadZone.addEventListener('dragleave', () => {
            uploadZone.style.borderColor = 'var(--border)';
        });
        uploadZone.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadZone.style.borderColor = 'var(--border)';
            if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
        });
        fileInput.addEventListener('change', (e) => {
            if (e.target.files.length) handleFile(e.target.files[0]);
        });

        async function handleFile(file) {
            const formData = new FormData();
            formData.append('file', file);
            try {
                const response = await fetch(getApiBase() + '/api/upload?source=' + currentSource, {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                if (data.success) {
                    patterns = data.patterns;
                    updatePatternsUI();
                    showToast(`Tải ${data.count} tổ hợp số thành công`, 'success');
                    addLog(`✅ Tải ${data.count} tổ hợp số`);
                } else {
                    showToast(data.error, 'error');
                }
            } catch (error) {
                showToast('Lỗi tải file: ' + error.message, 'error');
            } finally {
                resetFileInput(fileInput);
            }
        }

        // ============== FILE UPLOAD FOR SIMTHANGLONG PREFIXES ==============
        if (simUploadZone) {
            simUploadZone.addEventListener('click', () => simFileInput.click());
            simUploadZone.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); simFileInput.click(); } });
            simUploadZone.addEventListener('dragover', (e) => {
                e.preventDefault();
                simUploadZone.style.borderColor = 'var(--primary)';
            });
            simUploadZone.addEventListener('dragleave', () => {
                simUploadZone.style.borderColor = 'var(--border)';
            });
            simUploadZone.addEventListener('drop', (e) => {
                e.preventDefault();
                simUploadZone.style.borderColor = 'var(--border)';
                if (e.dataTransfer.files.length) handleSimPrefixFile(e.dataTransfer.files[0]);
            });
            simFileInput.addEventListener('change', (e) => {
                if (e.target.files.length) handleSimPrefixFile(e.target.files[0]);
            });
        }

        async function handleSimPrefixFile(file) {
            const formData = new FormData();
            formData.append('file', file);
            try {
                const response = await fetch(getApiBase() + '/api/upload?source=' + currentSource, {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                if (data.success) {
                    const existing = simthanglongPrefixInput.value.trim();
                    const newPrefixes = data.patterns.join(', ');
                    simthanglongPrefixInput.value = existing ? existing + ', ' + newPrefixes : newPrefixes;
                    updateSelectedPrefixes();
                    showToast(`Tải ${data.count} đầu số thành công`, 'success');
                    addLog(`✅ Tải ${data.count} đầu số từ CSV`);
                } else {
                    showToast(data.error, 'error');
                }
            } catch (error) {
                showToast('Lỗi kết nối server: ' + error.message, 'error');
            } finally {
                resetFileInput(simFileInput);
            }
        }

        // ============== PRESET LOADERS ==============
        function applyPatternPreset(key) {
            const values = PRESETS[key];
            if (!Array.isArray(values) || values.length === 0) return;
            let added = 0;
            values.forEach(p => {
                const v = String(p).trim();
                if (v && !patterns.includes(v)) { patterns.push(v); added++; }
            });
            updatePatternsUI();
            const label = PRESET_LABEL[key] || key;
            if (added > 0) {
                showToast(`Đã nạp ${added} tổ hợp từ "${label}"`, 'success');
                addLog(`⚡ Nạp preset "${label}": +${added} tổ hợp số`);
            } else {
                showToast(`"${label}" đã có sẵn trong danh sách`, 'info', 2000);
            }
        }

        function applySimPrefixPreset(key) {
            const values = PRESETS[key];
            if (!Array.isArray(values) || values.length === 0) return;
            const existing = simthanglongPrefixInput.value.trim();
            const joined = values.join(', ');
            simthanglongPrefixInput.value = existing ? existing + ', ' + joined : joined;
            updateSelectedPrefixes();
            const label = PRESET_LABEL[key] || key;
            showToast(`Đã nạp ${values.length} đầu số "${label}"`, 'success');
            addLog(`⚡ Nạp preset đầu số "${label}": +${values.length}`);
        }

        function applyVinaPreset(key) {
            const cfg = VINA_PRESETS[key];
            if (!cfg) return;

            applyPatternPreset(cfg.patternKey);

            const prefixSet = new Set(cfg.prefixes);
            prefixSelector.querySelectorAll('.prefix-btn').forEach(btn => {
                btn.classList.toggle('active', prefixSet.has(btn.dataset.prefix));
            });

            const traTruoc = document.getElementById('planTraTruoc');
            const traSau = document.getElementById('planTraSau');
            if (traTruoc) traTruoc.checked = cfg.planTraTruoc;
            if (traSau) traSau.checked = cfg.planTraSau;

            updateSelectedPrefixes();
            updatePlanTypeNote();

            showToast(`Đã áp dụng preset "${cfg.label}"`, 'success');
            addLog(`⚡ Preset Vinaphone "${cfg.label}": ${cfg.prefixes.join(', ')}`);
        }

        // ============== PATTERN MANAGEMENT ==============
        const PATTERN_VALID_RE = /^[\d\*]{1,10}$/;
        function addPatternManually() {
            const input = manualPatternInput.value.trim();
            if (!input) return;

            const tokens = input.split(/[,;\s]+/).map(p => p.trim()).filter(p => p.length > 0);
            if (tokens.length === 0) return;

            const valid = [];
            const invalid = [];
            tokens.forEach(p => (PATTERN_VALID_RE.test(p) ? valid : invalid).push(p));

            if (invalid.length) {
                const preview = invalid.slice(0, 3).join(', ') + (invalid.length > 3 ? '...' : '');
                showToast(`Bỏ qua ${invalid.length} tổ hợp không hợp lệ: ${preview}`, 'error');
                manualPatternInput.classList.add('input-invalid');
                setTimeout(() => manualPatternInput.classList.remove('input-invalid'), 500);
            }

            let addedCount = 0;
            valid.forEach(p => {
                if (!patterns.includes(p)) {
                    patterns.push(p);
                    addedCount++;
                }
            });

            if (addedCount > 0) {
                updatePatternsUI();
                showToast(`Đã thêm ${addedCount} tổ hợp số`, 'success');
                addLog(`✅ +${addedCount} tổ hợp số`);
            }
            manualPatternInput.value = '';
        }

        function updatePatternsUI() {
            patternCount.textContent = patterns.length;
            patternsPreview.textContent = '';
            const frag = document.createDocumentFragment();
            patterns.forEach((p, index) => {
                const tag = document.createElement('span');
                tag.className = 'pattern-tag';
                tag.appendChild(document.createTextNode(p + ' '));
                const rm = document.createElement('span');
                rm.className = 'pattern-remove';
                rm.title = 'Xóa';
                rm.textContent = '×';
                rm.addEventListener('click', () => removePattern(index));
                tag.appendChild(rm);
                frag.appendChild(tag);
            });
            patternsPreview.appendChild(frag);
            setVisible(patternsContainer, patterns.length > 0);
            startBtn.disabled = patterns.length === 0;
        }

        function removePattern(index) {
            patterns.splice(index, 1);
            updatePatternsUI();
            showToast('Đã xóa tổ hợp số', 'info', 2000);
            addLog(`➖ Xóa 1 tổ hợp số`);
        }

        function clearAllPatterns() {
            if (patterns.length === 0) return;
            const n = patterns.length;
            patterns = [];
            updatePatternsUI();
            showToast(`Đã xóa toàn bộ ${n} tổ hợp số`, 'info');
            addLog(`🗑️ Xóa toàn bộ ${n} tổ hợp số`);
        }

        function clearSimPrefixInput() {
            if (!simthanglongPrefixInput.value.trim()) return;
            simthanglongPrefixInput.value = '';
            updateSelectedPrefixes();
            showToast('Đã xóa toàn bộ đầu số', 'info');
            addLog('🗑️ Xóa toàn bộ đầu số Simthanglong');
        }

        addPatternBtn.addEventListener('click', addPatternManually);
        manualPatternInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') addPatternManually();
        });

        // ============== CLEAR-ALL BUTTONS WIRING ==============
        const clearAllPatternsBtn = document.getElementById('clearAllPatternsBtn');
        if (clearAllPatternsBtn) clearAllPatternsBtn.addEventListener('click', clearAllPatterns);
        const clearSimPrefixBtn = document.getElementById('clearSimPrefixBtn');
        if (clearSimPrefixBtn) clearSimPrefixBtn.addEventListener('click', clearSimPrefixInput);

        // ============== PRESET CHIPS WIRING ==============
        const patternPresetRow = document.getElementById('patternPresetRow');
        if (patternPresetRow) {
            patternPresetRow.addEventListener('click', (e) => {
                const chip = e.target.closest('.preset-chip');
                if (chip && chip.dataset.preset) applyPatternPreset(chip.dataset.preset);
            });
        }
        const simPrefixPresetRow = document.getElementById('simPrefixPresetRow');
        if (simPrefixPresetRow) {
            simPrefixPresetRow.addEventListener('click', (e) => {
                const chip = e.target.closest('.preset-chip');
                if (chip && chip.dataset.preset) applySimPrefixPreset(chip.dataset.preset);
            });
        }
        const vinaPresetRow = document.getElementById('vinaPresetRow');
        if (vinaPresetRow) {
            vinaPresetRow.addEventListener('click', (e) => {
                const chip = e.target.closest('.preset-chip');
                if (chip && chip.dataset.preset) applyVinaPreset(chip.dataset.preset);
            });
        }

        // ============== PREFIX SELECTOR ==============
        prefixSelector.addEventListener('click', (e) => {
            if (e.target.classList.contains('prefix-btn')) {
                e.target.classList.toggle('active');
                updateSelectedPrefixes();
                updatePlanTypeNote();
            }
        });

        function updateSelectedPrefixes() {
            if (currentSource === 'simthanglong') {
                const inputValue = simthanglongPrefixInput.value.trim();
                selectedPrefixes = inputValue ? inputValue.split(/[,;\s]+/).map(p => p.trim()).filter(p => p.length > 0) : [];
            } else {
                selectedPrefixes = Array.from(prefixSelector.querySelectorAll('.prefix-btn.active')).map(btn => btn.dataset.prefix);
            }
        }

        // Đọc plan types được chọn từ checkbox
        function getSelectedPlanTypes() {
            const types = [];
            if (document.getElementById('planTraTruoc')?.checked) types.push('Trả trước');
            if (document.getElementById('planTraSau')?.checked) types.push('Trả sau');
            return types;
        }

        // Hiển thị note khi chỉ chọn Trả trước (091 sẽ bị bỏ qua)
        function updatePlanTypeNote() {
            const note = document.getElementById('planTypeNote');
            if (!note) return;
            const traTruoc = document.getElementById('planTraTruoc')?.checked;
            const traSau = document.getElementById('planTraSau')?.checked;
            const has091 = selectedPrefixes.includes('091');
            if (has091 && traTruoc && !traSau) {
                note.textContent = '⚠️ 091 không có Trả trước, sẽ bỏ qua 091';
            } else {
                note.textContent = '';
            }
        }

        // Lắng nghe thay đổi checkbox
        document.getElementById('planTraTruoc')?.addEventListener('change', () => {
            updateSelectedPrefixes();
            updatePlanTypeNote();
        });
        document.getElementById('planTraSau')?.addEventListener('change', () => {
            updateSelectedPrefixes();
            updatePlanTypeNote();
        });

        // ============== START CRAWL ==============
        startBtn.addEventListener('click', async () => {
            if (patterns.length === 0) {
                showToast('Vui lòng nhập tổ hợp số', 'error');
                return;
            }

            if (currentSource === 'vinaphone' && selectedPrefixes.length === 0) {
                showToast('Vui lòng chọn đầu số', 'error');
                return;
            }
            if (currentSource === 'simthanglong') {
                updateSelectedPrefixes();
                if (selectedPrefixes.length === 0) {
                    showToast('Vui lòng nhập đầu số', 'error');
                    return;
                }
            }

            // Kiểm tra loại hình (chỉ với Vinaphone)
            const planTypes = currentSource === 'vinaphone' ? getSelectedPlanTypes() : ['Trả trước', 'Trả sau'];
            if (currentSource === 'vinaphone' && planTypes.length === 0) {
                showToast('Vui lòng chọn ít nhất một loại hình (Trả trước / Trả sau)', 'error');
                return;
            }

            setButtonLoading(startBtn);
            try {
                const response = await fetch(getApiBase() + '/api/start', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ patterns, prefixes: selectedPrefixes, source: currentSource, plan_types: planTypes })
                });
                const data = await response.json();

                if (data.success) {
                    isRunning = true;
                    startTime = Date.now();
                    lastCrawlLogSeq = -1;
                    downloadBtn.disabled = true;
                    setVisible(stopBtn, true);
                    stopBtn.disabled = false;
                    stopBtn.textContent = '⏸️ Dừng';
                    startStatusPolling();
                    startElapsedTimer();
                    showToast('Bắt đầu thu thập...', 'info');
                    addLog('🚀 Bắt đầu thu thập...');
                } else {
                    clearButtonLoading(startBtn);
                    showToast(data.error || 'Không thể bắt đầu thu thập', 'error');
                }
            } catch (error) {
                clearButtonLoading(startBtn);
                showToast('Lỗi kết nối server: ' + error.message, 'error');
            }
        });

        // ============== STATUS POLLING (CRAWL) ==============
        function startStatusPolling() {
            if (statusInterval) clearInterval(statusInterval);
            statusInterval = setInterval(fetchStatus, 1500);
        }

        function startElapsedTimer() {
            if (elapsedInterval) clearInterval(elapsedInterval);
            elapsedInterval = setInterval(() => {
                if (startTime) {
                    const seconds = Math.floor((Date.now() - startTime) / 1000);
                    const mins = Math.floor(seconds / 60);
                    const secs = seconds % 60;
                    elapsed.textContent = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
                }
            }, 1000);
        }

        const BASE_DOC_TITLE = '📱 Tìm Số Điện Thoại';
        function updateDocumentTitle(percent, running) {
            document.title = running
                ? `(${percent}%) ${BASE_DOC_TITLE}`
                : BASE_DOC_TITLE;
        }

        async function fetchStatus() {
            try {
                const response = await fetch(getApiBase() + '/api/status?source=' + currentSource);
                const data = await response.json();
                updateUI(data);
            } catch (error) {
                console.error('Status fetch error:', error);
            }
        }

        function updateUI(data) {
            if (data.is_running) {
                statusBadge.className = 'status-badge status-running';
                statusBadge.textContent = '🔄 Đang chạy';
            } else if (data.found_count > 0 || data.stop_requested) {
                statusBadge.className = 'status-badge status-done';
                statusBadge.textContent = data.stop_requested ? '🛑 Đã dừng' : '✅ Xong';
                downloadBtn.disabled = false;
                setVisible(stopBtn, false);
                clearButtonLoading(startBtn);
                startBtn.disabled = false;
                if (isRunning) {
                    showToast(
                        data.stop_requested
                            ? `Đã dừng! Đã tìm được ${data.found_count} số`
                            : `Hoàn thành! Tìm thấy ${data.found_count} số`,
                        'success'
                    );
                    if (window.onCrawlFinished) window.onCrawlFinished('crawl', data);
                }
                isRunning = false;
                if (statusInterval) { clearInterval(statusInterval); statusInterval = null; }
                if (elapsedInterval) { clearInterval(elapsedInterval); elapsedInterval = null; }
            } else {
                statusBadge.className = 'status-badge status-idle';
                statusBadge.textContent = 'Chờ';
                setVisible(stopBtn, false);
            }

            const percent = data.total > 0 ? Math.round((data.progress / data.total) * 100) : 0;
            progressFill.style.width = percent + '%';
            updateProgressBar('progressBarCrawl', percent);
            progressText.textContent = `${data.progress} / ${data.total}`;
            progressPercent.textContent = percent + '%';
            currentPattern.textContent = data.current_pattern || '--';
            foundCount.textContent = data.found_count;
            updateDocumentTitle(percent, !!data.is_running);

            const nextSeq = data.log_sequence ?? lastCrawlLogSeq + 1;
            lastCrawlLogSeq = renderLogsIncremental(logContainer, data.logs, lastCrawlLogSeq, nextSeq);
        }

        function addLog(message) {
            const entry = document.createElement('div');
            entry.className = 'log-entry';
            entry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
            logContainer.appendChild(entry);
            logContainer.scrollTop = logContainer.scrollHeight;
        }

        // ============== FILE DOWNLOAD HELPER ==============
        // Kiểm tra có đang chạy trong pywebview (ứng dụng đóng gói) không
        function isInPywebview() {
            return !!(window.pywebview && window.pywebview.api);
        }

        async function downloadViaBlob(url, source) {
            // Nếu đang chạy trong pywebview → dùng native file dialog
            if (isInPywebview()) {
                try {
                    const result = await window.pywebview.api.save_csv(source);
                    if (result && result.success) {
                        showToast(result.message || 'Đã lưu file thành công', 'success');
                    } else {
                        const errMsg = (result && result.error) || 'Không thể lưu file';
                        if (errMsg !== 'Đã hủy lưu file') {
                            showToast(errMsg, 'error');
                        }
                    }
                } catch (err) {
                    showToast('Lỗi lưu file: ' + err.message, 'error');
                }
                return;
            }

            // Fallback: chạy trong trình duyệt thông thường → dùng blob download
            try {
                const response = await fetch(url);
                if (!response.ok) {
                    const errData = await response.json().catch(() => ({}));
                    showToast(errData.error || 'Không thể tải file', 'error');
                    return;
                }
                const disposition = response.headers.get('Content-Disposition') || '';
                let filename = 'results.csv';
                const match = disposition.match(/filename[^;=\n]*=(['"]?)([^'"\n;]*)/i);
                if (match && match[2]) filename = decodeURIComponent(match[2]);
                const blob = await response.blob();
                const blobUrl = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = blobUrl;
                a.download = filename;
                document.body.appendChild(a);
                a.click();
                setTimeout(() => { URL.revokeObjectURL(blobUrl); a.remove(); }, 200);
                showToast('Đã tải file: ' + filename, 'success');
            } catch (err) {
                showToast('Lỗi tải file: ' + err.message, 'error');
            }
        }

        // ============== DOWNLOAD & CLEAR (CRAWL) ==============
        downloadBtn.addEventListener('click', () => {
            downloadViaBlob(getApiBase() + '/api/download?source=' + currentSource, currentSource);
        });

        stopBtn.addEventListener('click', async () => {
            stopBtn.disabled = true;
            stopBtn.textContent = '⏳ Đang dừng...';
            try {
                const res = await fetch(getApiBase() + '/api/stop?source=' + currentSource, { method: 'POST' });
                const data = await res.json();
                if (data.success) {
                    showToast('Đã gửi lệnh dừng – chờ tổ hợp hiện tại xong...', 'info');
                    addLog('⏸️ Người dùng nhấn Dừng');
                } else {
                    showToast(data.error || 'Không thể dừng', 'error');
                    stopBtn.disabled = false;
                    stopBtn.textContent = '⏸️ Dừng';
                }
            } catch (err) {
                showToast('Lỗi kết nối: ' + err.message, 'error');
                stopBtn.disabled = false;
                stopBtn.textContent = '⏸️ Dừng';
            }
        });

        clearBtn.addEventListener('click', async () => {
            const ok = await confirmAction({
                title: 'Xoá tất cả kết quả?',
                message: `Hành động này sẽ xoá file kết quả của <b>${currentSource}</b>. Không thể hoàn tác.`,
                okLabel: '🗑️ Xoá',
            });
            if (!ok) return;
            try {
                await fetch(getApiBase() + '/api/clear?source=' + currentSource, { method: 'POST' });
                patterns = [];
                setVisible(patternsContainer, false);
                startBtn.disabled = true;
                downloadBtn.disabled = true;
                progressFill.style.width = '0%';
                updateProgressBar('progressBarCrawl', 0);
                progressText.textContent = '0 / 0';
                currentPattern.textContent = '--';
                foundCount.textContent = '0';
                progressPercent.textContent = '0%';
                elapsed.textContent = '00:00';
                statusBadge.className = 'status-badge status-idle';
                statusBadge.textContent = 'Chờ';
                logContainer.textContent = '';
                const idleEntry = document.createElement('div');
                idleEntry.className = 'log-entry';
                idleEntry.textContent = 'Sẵn sàng...';
                logContainer.appendChild(idleEntry);
                setVisible(stopBtn, false);
                lastCrawlLogSeq = -1;
                startTime = null;
                updateDocumentTitle(0, false);
                showToast('Đã xóa kết quả', 'info');
            } catch (error) {
                showToast('Lỗi: ' + error.message, 'error');
            }
        });

        // ============== INITIAL SETUP ==============
        fetchStatus();

        function initializePrefixContainer() {
            setVisible(prefixContainer, currentSource === 'vinaphone');
            setVisible(simthanglongPrefixContainer, currentSource === 'simthanglong');
            updateSelectedPrefixes();
        }
        initializePrefixContainer();

        // ============== TAB SWITCHING (with ARIA) ==============
        const tabBtns = document.querySelectorAll('.tab-btn');
        tabBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                // Update ARIA states
                tabBtns.forEach(b => {
                    b.classList.remove('active');
                    b.setAttribute('aria-selected', 'false');
                });
                btn.classList.add('active');
                btn.setAttribute('aria-selected', 'true');

                // Update active tab content
                document.querySelectorAll('.tab-content').forEach(tab => tab.classList.remove('active'));
                const tabId = btn.dataset.tab + '-tab';
                document.getElementById(tabId).classList.add('active');
            });
        });

        // ============== CHECK SỐ FEATURE ==============
        const checkUploadZone = document.getElementById('checkUploadZone');
        const checkFileInput = document.getElementById('checkFileInput');
        const checkFileInfo = document.getElementById('checkFileInfo');
        const checkPhoneCount = document.getElementById('checkPhoneCount');
        const checkPhonesPreview = document.getElementById('checkPhonesPreview');
        const startCheckBtn = document.getElementById('startCheckBtn');
        const checkDownloadBtn = document.getElementById('checkDownloadBtn');
        const checkClearBtn = document.getElementById('checkClearBtn');
        const checkStatusBadge = document.getElementById('checkStatusBadge');
        const checkProgressFill = document.getElementById('checkProgressFill');
        const checkProgressText = document.getElementById('checkProgressText');
        const checkTotalCount = document.getElementById('checkTotalCount');
        const checkExistsCount = document.getElementById('checkExistsCount');
        const checkSoldCount = document.getElementById('checkSoldCount');
        const checkErrorCount = document.getElementById('checkErrorCount');
        const checkProgressPercent = document.getElementById('checkProgressPercent');
        const checkElapsed = document.getElementById('checkElapsed');
        const checkLogContainer = document.getElementById('checkLogContainer');
        const onlyExistingCheckbox = document.getElementById('onlyExistingCheckbox');
        const checkConcurrency = document.getElementById('checkConcurrency');
        const checkBatchSize = document.getElementById('checkBatchSize');

        let checkPhones = [];
        let isCheckRunning = false;
        let checkStartTime = null;
        let checkStatusInterval = null;
        let checkElapsedInterval = null;

        const CHECK_API_BASE = '';

        // File upload handlers for check
        checkUploadZone.addEventListener('click', () => checkFileInput.click());
        checkUploadZone.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); checkFileInput.click(); } });
        checkUploadZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            checkUploadZone.style.borderColor = 'var(--primary)';
        });
        checkUploadZone.addEventListener('dragleave', () => {
            checkUploadZone.style.borderColor = 'var(--border)';
        });
        checkUploadZone.addEventListener('drop', (e) => {
            e.preventDefault();
            checkUploadZone.style.borderColor = 'var(--border)';
            if (e.dataTransfer.files.length) handleCheckFile(e.dataTransfer.files[0]);
        });
        checkFileInput.addEventListener('change', (e) => {
            if (e.target.files.length) handleCheckFile(e.target.files[0]);
        });

        async function handleCheckFile(file) {
            const formData = new FormData();
            formData.append('file', file);
            try {
                const response = await fetch(CHECK_API_BASE + '/api/upload?source=check', {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                if (data.success) {
                    checkPhones = data.phones;
                    checkPhoneCount.textContent = data.count;
                    const previewText = checkPhones.slice(0, 20).join(', ') + (checkPhones.length > 20 ? '...' : '');
                    checkPhonesPreview.textContent = previewText;
                    checkFileInfo.classList.remove('hidden');
                    checkFileInfo.classList.add('mb-12');
                    startCheckBtn.disabled = false;
                    showToast(`Tải ${data.count} số điện thoại thành công`, 'success');
                    addCheckLog(`✅ Tải ${data.count} số điện thoại`);
                } else {
                    showToast(data.error, 'error');
                }
            } catch (error) {
                showToast('Lỗi kết nối server check: ' + error.message, 'error');
            } finally {
                resetFileInput(checkFileInput);
            }
        }

        // Start check
        startCheckBtn.addEventListener('click', async () => {
            if (checkPhones.length === 0) {
                showToast('Vui lòng tải file CSV chứa danh sách số điện thoại', 'error');
                return;
            }

            setButtonLoading(startCheckBtn);
            try {
                const response = await fetch(CHECK_API_BASE + '/api/start', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        source: 'check',
                        phones: checkPhones,
                        only_existing: onlyExistingCheckbox.checked,
                        concurrency: parseInt(checkConcurrency.value) || 5,
                        batch_size: parseInt(checkBatchSize.value) || 100
                    })
                });
                const data = await response.json();

                if (data.success) {
                    isCheckRunning = true;
                    checkStartTime = Date.now();
                    lastCheckLogSeq = -1;
                    checkDownloadBtn.disabled = true;
                    startCheckStatusPolling();
                    startCheckElapsedTimer();
                    showToast('Bắt đầu kiểm tra số...', 'info');
                    addCheckLog('🔍 Bắt đầu kiểm tra số...');
                } else {
                    clearButtonLoading(startCheckBtn);
                    showToast(data.error || 'Không thể bắt đầu kiểm tra', 'error');
                }
            } catch (error) {
                clearButtonLoading(startCheckBtn);
                showToast('Lỗi: ' + error.message, 'error');
            }
        });

        // ============== STATUS POLLING (CHECK) ==============
        function startCheckStatusPolling() {
            if (checkStatusInterval) clearInterval(checkStatusInterval);
            checkStatusInterval = setInterval(fetchCheckStatus, 1500);
        }

        function startCheckElapsedTimer() {
            if (checkElapsedInterval) clearInterval(checkElapsedInterval);
            checkElapsedInterval = setInterval(() => {
                if (checkStartTime) {
                    const seconds = Math.floor((Date.now() - checkStartTime) / 1000);
                    const mins = Math.floor(seconds / 60);
                    const secs = seconds % 60;
                    checkElapsed.textContent = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
                }
            }, 1000);
        }

        async function fetchCheckStatus() {
            try {
                const response = await fetch(CHECK_API_BASE + '/api/status?source=check');
                const data = await response.json();
                updateCheckUI(data);
            } catch (error) {
                console.error('Check status fetch error:', error);
            }
        }

        function updateCheckUI(data) {
            const currentPhoneDisplay = document.getElementById('currentPhoneDisplay');

            if (data.is_running) {
                checkStatusBadge.className = 'status-badge status-running';
                checkStatusBadge.textContent = '🔄 Đang kiểm tra';
                currentPhoneDisplay.classList.remove('hidden');
            } else if (data.total > 0 && (data.progress >= data.total || data.stop_requested)) {
                checkStatusBadge.className = 'status-badge status-done';
                checkStatusBadge.textContent = data.stop_requested ? '🛑 Đã dừng' : '✅ Xong';
                checkDownloadBtn.disabled = false;
                clearButtonLoading(startCheckBtn);
                startCheckBtn.disabled = false;
                if (isCheckRunning) {
                    showToast(`Kiểm tra xong! Còn tồn tại: ${data.exists_count || 0}`, 'success');
                    if (window.onCrawlFinished) window.onCrawlFinished('check', data);
                }
                isCheckRunning = false;
                currentPhoneDisplay.classList.add('hidden');
                if (checkStatusInterval) { clearInterval(checkStatusInterval); checkStatusInterval = null; }
                if (checkElapsedInterval) { clearInterval(checkElapsedInterval); checkElapsedInterval = null; }
            } else {
                checkStatusBadge.className = 'status-badge status-idle';
                checkStatusBadge.textContent = 'Chờ';
                currentPhoneDisplay.classList.add('hidden');
            }

            const percent = data.total > 0 ? Math.round((data.progress / data.total) * 100) : 0;
            checkProgressFill.style.width = percent + '%';
            updateProgressBar('progressBarCheck', percent);
            checkProgressText.textContent = `${data.progress} / ${data.total}`;
            checkProgressPercent.textContent = percent + '%';

            // Hiển thị số điện thoại đang check
            const checkCurrentPhone = document.getElementById('checkCurrentPhone');
            checkCurrentPhone.textContent = data.current_phone || '--';

            checkTotalCount.textContent = data.total || 0;
            checkExistsCount.textContent = data.exists_count || 0;
            checkSoldCount.textContent = data.sold_count || 0;
            checkErrorCount.textContent = data.error_count || 0;
            updateDocumentTitle(percent, !!data.is_running);

            const nextSeq = data.log_sequence ?? lastCheckLogSeq + 1;
            lastCheckLogSeq = renderLogsIncremental(checkLogContainer, data.logs, lastCheckLogSeq, nextSeq);
        }

        function addCheckLog(message) {
            const entry = document.createElement('div');
            entry.className = 'log-entry';
            entry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
            checkLogContainer.appendChild(entry);
            checkLogContainer.scrollTop = checkLogContainer.scrollHeight;
        }

        // ============== DOWNLOAD & CLEAR (CHECK) ==============
        checkDownloadBtn.addEventListener('click', () => {
            downloadViaBlob(CHECK_API_BASE + '/api/download?source=check', 'check');
        });

        checkClearBtn.addEventListener('click', async () => {
            const ok = await confirmAction({
                title: 'Xoá tất cả kết quả kiểm tra?',
                message: 'Hành động này sẽ xoá toàn bộ kết quả kiểm tra. Không thể hoàn tác.',
                okLabel: '🗑️ Xoá',
            });
            if (!ok) return;
            try {
                await fetch(CHECK_API_BASE + '/api/clear?source=check', { method: 'POST' });
                checkPhones = [];
                checkFileInfo.classList.add('hidden');
                startCheckBtn.disabled = true;
                checkDownloadBtn.disabled = true;
                checkProgressFill.style.width = '0%';
                updateProgressBar('progressBarCheck', 0);
                checkProgressText.textContent = '0 / 0';
                document.getElementById('checkCurrentPhone').textContent = '--';
                checkTotalCount.textContent = '0';
                checkExistsCount.textContent = '0';
                checkSoldCount.textContent = '0';
                checkErrorCount.textContent = '0';
                checkProgressPercent.textContent = '0%';
                checkElapsed.textContent = '00:00';
                checkStatusBadge.className = 'status-badge status-idle';
                checkStatusBadge.textContent = 'Chờ';
                checkLogContainer.textContent = '';
                const idleEntry = document.createElement('div');
                idleEntry.className = 'log-entry';
                idleEntry.textContent = 'Sẵn sàng kiểm tra số...';
                checkLogContainer.appendChild(idleEntry);
                lastCheckLogSeq = -1;
                checkStartTime = null;
                updateDocumentTitle(0, false);
                showToast('Đã xóa kết quả kiểm tra', 'info');
            } catch (error) {
                showToast('Lỗi: ' + error.message, 'error');
            }
        });


        // ════════════════════════════════════════════════════════════════════
        //  CONFIRM DIALOG (thay thế confirm() native)
        // ════════════════════════════════════════════════════════════════════
        const confirmOverlay = document.getElementById('confirmOverlay');
        const confirmTitleEl = document.getElementById('confirmTitle');
        const confirmMsgEl = document.getElementById('confirmMsg');
        const confirmOkBtn = document.getElementById('confirmOkBtn');
        const confirmCancelBtn = document.getElementById('confirmCancelBtn');
        let _confirmResolver = null;

        function confirmAction({ title = 'Xác nhận', message = '', okLabel = 'Đồng ý' } = {}) {
            return new Promise(resolve => {
                if (!confirmOverlay) { resolve(window.confirm(message || title)); return; }
                confirmTitleEl.textContent = title;
                confirmMsgEl.innerHTML = message;
                confirmOkBtn.textContent = okLabel;
                confirmOverlay.classList.add('show');
                _confirmResolver = resolve;
                setTimeout(() => confirmOkBtn.focus(), 0);
            });
        }

        function _closeConfirm(value) {
            confirmOverlay.classList.remove('show');
            const r = _confirmResolver; _confirmResolver = null;
            if (r) r(value);
        }

        if (confirmOkBtn) confirmOkBtn.addEventListener('click', () => _closeConfirm(true));
        if (confirmCancelBtn) confirmCancelBtn.addEventListener('click', () => _closeConfirm(false));
        if (confirmOverlay) confirmOverlay.addEventListener('click', (e) => {
            if (e.target === confirmOverlay) _closeConfirm(false);
        });
        document.addEventListener('keydown', (e) => {
            if (!confirmOverlay || !confirmOverlay.classList.contains('show')) return;
            if (e.key === 'Escape') { e.preventDefault(); _closeConfirm(false); }
            if (e.key === 'Enter')  { e.preventDefault(); _closeConfirm(true); }
        });

        // ════════════════════════════════════════════════════════════════════
        //  COLLAPSIBLE LOG SECTIONS
        // ════════════════════════════════════════════════════════════════════
        document.querySelectorAll('.log-toggle').forEach(btn => {
            btn.addEventListener('click', () => {
                const section = btn.closest('.log-section');
                if (!section) return;
                const collapsed = section.classList.toggle('collapsed');
                btn.setAttribute('aria-expanded', String(!collapsed));
            });
        });

        // ════════════════════════════════════════════════════════════════════
        //  KEYBOARD SHORTCUTS
        // ════════════════════════════════════════════════════════════════════
        document.addEventListener('keydown', (e) => {
            // Skip if confirm modal is open (its own handler will deal with keys)
            if (confirmOverlay && confirmOverlay.classList.contains('show')) return;

            const inField = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
            const mod = e.metaKey || e.ctrlKey;
            const activeTab = document.querySelector('.tab-btn.active')?.dataset.tab;

            // Ctrl/⌘ + Enter → Start
            if (mod && e.key === 'Enter') {
                const btn = activeTab === 'check' ? startCheckBtn : startBtn;
                if (btn && !btn.disabled) { e.preventDefault(); btn.click(); }
            }
            // Esc → Stop
            else if (e.key === 'Escape' && !inField) {
                if (activeTab === 'crawl' && isRunning && stopBtn && !stopBtn.classList.contains('hidden')) {
                    e.preventDefault(); stopBtn.click();
                }
            }
            // Ctrl/⌘ + K → focus search/input
            else if (mod && (e.key === 'k' || e.key === 'K')) {
                e.preventDefault();
                if (activeTab === 'crawl' && manualPatternInput) manualPatternInput.focus();
                else if (activeTab === 'check' && checkFileInput) checkFileInput.click();
            }
            // 1 / 2 → switch tab (only when not typing)
            else if (!inField && !mod && (e.key === '1' || e.key === '2')) {
                const target = e.key === '1' ? 'tab-crawl' : 'tab-check';
                const btn = document.getElementById(target);
                if (btn) { e.preventDefault(); btn.click(); }
            }
        });

        // ════════════════════════════════════════════════════════════════════
        //  COMPLETION NOTIFICATION + TITLE FLASH
        // ════════════════════════════════════════════════════════════════════
        let _titleFlashInterval = null;
        function _stopTitleFlash() {
            if (_titleFlashInterval) { clearInterval(_titleFlashInterval); _titleFlashInterval = null; }
            document.title = BASE_DOC_TITLE;
        }

        function _flashDoneTitle(message) {
            _stopTitleFlash();
            const original = document.title;
            let on = true;
            _titleFlashInterval = setInterval(() => {
                document.title = on ? message : original;
                on = !on;
            }, 1000);
            // Stop when window regains focus, or after 30s
            const stop = () => { _stopTitleFlash(); window.removeEventListener('focus', stop); };
            window.addEventListener('focus', stop, { once: true });
            setTimeout(stop, 30000);
        }

        async function _notifyCrawlDone(key, data) {
            try {
                if ('Notification' in window && Notification.permission === 'default') {
                    try { await Notification.requestPermission(); } catch {}
                }
                const isCheck = key === 'check';
                const count = isCheck ? (data.exists_count || 0) : (data.found_count || 0);
                const title = isCheck ? '✅ Kiểm tra xong' : '✅ Tìm số xong';
                const body  = isCheck
                    ? `Còn tồn tại: ${count} số`
                    : `Tìm được ${count} số`;
                if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {
                    try { new Notification(title, { body, icon: '/static/app_icon.png' }); } catch {}
                }
                if (document.hidden) _flashDoneTitle(`(${count}) ${title}`);
            } catch {}
        }

        window.onCrawlFinished = _notifyCrawlDone;
