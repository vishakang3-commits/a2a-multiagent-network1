/**
 * Loan Verification Portal - Clean & Simple Frontend
 * Handles Loan Officer & Accountant authentication (login/logout),
 * borrower consent letter upload, multi-agent verification,
 * corner status indicator, and plain-English adjudication.
 */

class LoanVerificationApp {
    constructor() {
        this.sampleLetters = [];
        this.selectedFile = null;
        this.selectedLetterContent = "";
        this.selectedApplicantId = "APP-001";
        this.currentVerification = null;
        this.isVerifying = false;

        // 3-Portal Store
        this.uploadedFiles = { consent: null, msme: null, bank: null };
        this.uploadedTexts = { consent: "", msme: "", bank: "" };

        // Always require manual login on page load; do not automatically log in
        this.currentUser = null;
        try {
            localStorage.removeItem("loan_portal_user");
        } catch (e) {}

        // Security CAPTCHA store
        this.captchas = { login: "", register: "" };

        this.init();
    }

    async init() {
        this.bindEvents();
        this.applyAuthState();
        this.initDropzones();

        // Generate initial security CAPTCHAs
        this.generateCaptcha("login");
        this.generateCaptcha("register");

        await this.loadAuditLogs();
        await this.loadAgentCards();
    }

    bindEvents() {
        const dropzone = document.getElementById("dropzone");
        const fileInput = document.getElementById("fileInput");
        const btnBrowse = document.getElementById("btnBrowse");
        const btnStartVerify = document.getElementById("btnStartVerify");
        const btnTogglePreview = document.getElementById("btnTogglePreview");
        const btnToggleTech = document.getElementById("btnToggleTech");
        const btnLogout = document.getElementById("btnLogout");

        // Auth logout
        if (btnLogout) {
            btnLogout.addEventListener("click", () => this.handleLogout());
        }

        // Browse click
        if (btnBrowse && fileInput) {
            btnBrowse.addEventListener("click", (e) => {
                e.stopPropagation();
                e.preventDefault();
                fileInput.click();
            });
            dropzone.addEventListener("click", (e) => {
                if (e.target !== btnBrowse) fileInput.click();
            });

            fileInput.addEventListener("change", (e) => {
                if (e.target.files && e.target.files.length > 0) {
                    this.handleFileSelected(e.target.files[0]);
                }
            });
        }

        // Drag and Drop
        if (dropzone) {
            dropzone.addEventListener("dragover", (e) => {
                e.preventDefault();
                dropzone.classList.add("drag-over");
            });
            dropzone.addEventListener("dragleave", () => {
                dropzone.classList.remove("drag-over");
            });
            dropzone.addEventListener("drop", (e) => {
                e.preventDefault();
                dropzone.classList.remove("drag-over");
                if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                    this.handleFileSelected(e.dataTransfer.files[0]);
                }
            });
        }

        // Verify button
        if (btnStartVerify) {
            btnStartVerify.addEventListener("click", () => this.runVerification());
        }

        // Toggle letter preview
        if (btnTogglePreview) {
            btnTogglePreview.addEventListener("click", () => {
                const previewEl = document.getElementById("letterTextPreview");
                const isHidden = previewEl.style.display === "none";
                previewEl.style.display = isHidden ? "block" : "none";
                btnTogglePreview.textContent = isHidden ? "Hide Letter Text" : "View Letter Text";
            });
        }

        // Toggle technical accordion
        if (btnToggleTech) {
            btnToggleTech.addEventListener("click", () => {
                const techContent = document.getElementById("techContent");
                const chevron = document.getElementById("techChevron");
                const isHidden = techContent.style.display === "none";
                techContent.style.display = isHidden ? "flex" : "none";
                chevron.style.transform = isHidden ? "rotate(180deg)" : "rotate(0deg)";
            });
        }
    }

    // Update UI based on logged in / logged out state
    applyAuthState() {
        const loginSection = document.getElementById("loginSection");
        const portalMainView = document.getElementById("portalMainView");
        const userBadge = document.getElementById("userBadge");
        const btnLogout = document.getElementById("btnLogout");
        const headerUserName = document.getElementById("headerUserName");
        const headerUserRole = document.getElementById("headerUserRole");
        const userAvatarText = document.getElementById("userAvatarText");
        const officerNameInput = document.getElementById("officerName");

        if (this.currentUser) {
            loginSection.style.display = "none";
            portalMainView.style.display = "flex";
            userBadge.style.display = "flex";
            btnLogout.style.display = "inline-flex";

            headerUserName.textContent = this.currentUser.full_name || this.currentUser.username;
            headerUserRole.textContent = this.currentUser.role || "Loan Officer";

            // Initials avatar
            const initials = (this.currentUser.full_name || this.currentUser.username || "SC")
                .split(" ")
                .map(n => n[0])
                .join("")
                .slice(0, 2)
                .toUpperCase();
            userAvatarText.textContent = initials;

            if (officerNameInput) {
                officerNameInput.value = this.currentUser.full_name || "Loan Officer Sarah Chen";
            }

            this.setCornerStatus("ready", "Ready: Upload letter");
        } else {
            loginSection.style.display = "block";
            portalMainView.style.display = "none";
            userBadge.style.display = "none";
            btnLogout.style.display = "none";

            this.setCornerStatus("ready", "🔒 Please Sign In");
        }
    }

    generateCaptcha(context) {
        const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
        let code = "";
        for (let i = 0; i < 5; i++) {
            code += chars.charAt(Math.floor(Math.random() * chars.length));
        }
        this.captchas[context] = code;

        const canvasId = context === "register" ? "regCaptchaCanvas" : "loginCaptchaCanvas";
        const canvas = document.getElementById(canvasId);
        if (!canvas) return;

        const ctx = canvas.getContext("2d");
        const w = canvas.width;
        const h = canvas.height;

        // Background
        ctx.fillStyle = "#f1f5f9";
        ctx.fillRect(0, 0, w, h);

        // Security noise lines
        const colors = ["#cbd5e1", "#94a3b8", "#64748b", "#3b82f6"];
        for (let i = 0; i < 4; i++) {
            ctx.strokeStyle = colors[i % colors.length];
            ctx.lineWidth = 1 + Math.random() * 1.5;
            ctx.beginPath();
            ctx.moveTo(Math.random() * w, Math.random() * h);
            ctx.bezierCurveTo(
                Math.random() * w, Math.random() * h,
                Math.random() * w, Math.random() * h,
                Math.random() * w, Math.random() * h
            );
            ctx.stroke();
        }

        // Noise dots
        for (let i = 0; i < 25; i++) {
            ctx.fillStyle = colors[Math.floor(Math.random() * colors.length)];
            ctx.beginPath();
            ctx.arc(Math.random() * w, Math.random() * h, 1, 0, Math.PI * 2);
            ctx.fill();
        }

        // Draw distorted text
        ctx.textBaseline = "middle";
        const charSpacing = (w - 20) / 5;
        for (let i = 0; i < code.length; i++) {
            const char = code[i];
            ctx.save();
            const x = 12 + i * charSpacing;
            const y = h / 2 + (Math.random() * 4 - 2);
            const angle = (Math.random() * 24 - 12) * Math.PI / 180;
            ctx.translate(x, y);
            ctx.rotate(angle);
            ctx.font = `bold ${19 + Math.floor(Math.random() * 4)}px monospace`;
            ctx.fillStyle = "#1e293b";
            ctx.fillText(char, 0, 0);
            ctx.restore();
        }
    }

    autoFillCaptcha(context) {
        const inputId = context === "register" ? "regCaptchaInput" : "loginCaptchaInput";
        const input = document.getElementById(inputId);
        if (input && this.captchas[context]) {
            input.value = this.captchas[context];
        }
    }

    switchAuthTab(tab) {
        const tabBtnSignIn = document.getElementById("tabBtnSignIn");
        const tabBtnRegister = document.getElementById("tabBtnRegister");
        const loginForm = document.getElementById("loginForm");
        const registerForm = document.getElementById("registerForm");
        const loginError = document.getElementById("loginError");
        const registerError = document.getElementById("registerError");

        if (loginError) loginError.style.display = "none";
        if (registerError) registerError.style.display = "none";

        if (tab === "register") {
            tabBtnRegister.classList.add("active");
            tabBtnSignIn.classList.remove("active");
            loginForm.style.display = "none";
            registerForm.style.display = "flex";
            this.generateCaptcha("register");
        } else {
            tabBtnSignIn.classList.add("active");
            tabBtnRegister.classList.remove("active");
            loginForm.style.display = "flex";
            registerForm.style.display = "none";
            this.generateCaptcha("login");
        }
    }

    async handleRegister() {
        const fullNameInput = document.getElementById("regFullName");
        const emailInput = document.getElementById("regEmail");
        const roleInput = document.getElementById("regRole");
        const passwordInput = document.getElementById("regPassword");
        const captchaInput = document.getElementById("regCaptchaInput");
        const errorEl = document.getElementById("registerError");
        const successEl = document.getElementById("registerSuccess");
        const btn = document.getElementById("btnRegisterSubmit");

        errorEl.style.display = "none";
        successEl.style.display = "none";

        const fullName = fullNameInput.value.trim();
        const email = emailInput.value.trim();
        const role = roleInput.value;
        const password = passwordInput.value.trim();
        const enteredCaptcha = (captchaInput.value || "").trim().toUpperCase();

        if (!fullName || !email || !password) {
            errorEl.textContent = "Please fill in all registration fields.";
            errorEl.style.display = "block";
            return;
        }

        // Verify CAPTCHA
        if (enteredCaptcha !== this.captchas.register.toUpperCase()) {
            errorEl.textContent = "Security CAPTCHA does not match. Please re-enter the code.";
            errorEl.style.display = "block";
            this.generateCaptcha("register");
            captchaInput.value = "";
            return;
        }

        btn.disabled = true;
        btn.textContent = "Creating Account...";

        try {
            const res = await fetch("/api/register", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    full_name: fullName,
                    email: email,
                    role: role,
                    password: password
                })
            });

            const data = await res.json();
            if (res.ok && data.success) {
                successEl.textContent = `Account created! Welcome, ${data.user.full_name}. Logging in...`;
                successEl.style.display = "block";

                this.currentUser = data.user;
                localStorage.setItem("loan_portal_user", JSON.stringify(data.user));

                setTimeout(() => {
                    this.applyAuthState();
                }, 800);
            } else {
                errorEl.textContent = data.detail || "Registration failed. Please check your details.";
                errorEl.style.display = "block";
                this.generateCaptcha("register");
            }
        } catch (err) {
            errorEl.textContent = "Unable to connect to server to register. Please check backend.";
            errorEl.style.display = "block";
        } finally {
            btn.disabled = false;
            btn.textContent = "Register Official Account & Sign In";
        }
    }

    async handleLogin() {
        const usernameInput = document.getElementById("loginUsername");
        const passwordInput = document.getElementById("loginPassword");
        const captchaInput = document.getElementById("loginCaptchaInput");
        const errorEl = document.getElementById("loginError");
        const btn = document.getElementById("btnLoginSubmit");

        const username = usernameInput.value.trim();
        const password = passwordInput.value.trim();
        const enteredCaptcha = (captchaInput.value || "").trim().toUpperCase();

        errorEl.style.display = "none";

        if (!username || !password) {
            errorEl.textContent = "Please enter both username/email and password.";
            errorEl.style.display = "block";
            return;
        }

        // Verify CAPTCHA
        if (enteredCaptcha !== this.captchas.login.toUpperCase()) {
            errorEl.textContent = "Security CAPTCHA does not match. Please re-enter the code.";
            errorEl.style.display = "block";
            this.generateCaptcha("login");
            captchaInput.value = "";
            return;
        }

        btn.disabled = true;
        btn.textContent = "Signing In...";

        try {
            const res = await fetch("/api/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username, password })
            });

            const data = await res.json();
            if (res.ok && data.success) {
                this.currentUser = data.user;
                localStorage.setItem("loan_portal_user", JSON.stringify(data.user));
                this.applyAuthState();
            } else {
                errorEl.textContent = data.detail || "Invalid username or password.";
                errorEl.style.display = "block";
                this.generateCaptcha("login");
            }
        } catch (err) {
            errorEl.textContent = "Unable to connect to login server. Please ensure backend is running.";
            errorEl.style.display = "block";
        } finally {
            btn.disabled = false;
            btn.textContent = "Sign In to Portal";
        }
    }

    quickLogin(username, password) {
        document.getElementById("loginUsername").value = username;
        document.getElementById("loginPassword").value = password;
        this.autoFillCaptcha("login");
        this.handleLogin();
    }

    async handleLogout() {
        try {
            await fetch("/api/logout", { method: "POST" });
        } catch (e) {
            // Ignore network errors on logout
        }

        localStorage.removeItem("loan_portal_user");
        this.currentUser = null;
        this.applyAuthState();
        // Regenerate captchas for fresh login screen
        setTimeout(() => {
            this.generateCaptcha("login");
            this.generateCaptcha("register");
        }, 100);
    }

    // Set corner status in the small, right-hand corner
    setCornerStatus(type, text) {
        const pill = document.getElementById("cornerStatus");
        const label = document.getElementById("cornerStatusText");

        pill.className = `status-pill status-${type}`;
        label.textContent = text;
    }

    // =========================================================================
    // SIMPLE 3-PORTAL MANUAL INTAKE (CONSENT, MSME, BANK STATEMENT)
    // =========================================================================

    initDropzones() {
        ['consent', 'msme', 'bank'].forEach(key => {
            const cap = key.charAt(0).toUpperCase() + key.slice(1);
            const dz = document.getElementById(`dz${cap}`);
            const input = document.getElementById(`input${cap}`);
            if (!dz || !input) return;

            dz.addEventListener('click', (e) => {
                if (e.target !== input) input.click();
            });

            dz.addEventListener('dragover', (e) => {
                e.preventDefault();
                dz.classList.add('dragover');
            });
            dz.addEventListener('dragleave', () => {
                dz.classList.remove('dragover');
            });
            dz.addEventListener('drop', (e) => {
                e.preventDefault();
                dz.classList.remove('dragover');
                if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                    this.handleManualFile(key, e.dataTransfer.files[0]);
                }
            });
        });
    }

    handleManualFile(portalKey, file) {
        if (!file) return;
        this.uploadedFiles[portalKey] = file;

        const cap = portalKey.charAt(0).toUpperCase() + portalKey.slice(1);
        const statusEl = document.getElementById(`status${cap}`);
        const sizeStr = file.size > 1024 * 1024 
            ? `${(file.size / (1024 * 1024)).toFixed(1)} MB` 
            : `${(file.size / 1024).toFixed(1)} KB`;

        const isFake = /fake|revoked|expired|suspended|forged/i.test(file.name);

        if (statusEl) {
            statusEl.className = isFake ? 'portal-file-status attached-fake' : 'portal-file-status attached-genuine';
            statusEl.innerHTML = `
                <div class="status-left-wrap">
                    <span class="status-indicator-dot"></span>
                    <span class="status-indicator-text"><strong>${file.name}</strong> (${sizeStr})</span>
                </div>
                <button type="button" class="btn-remove-file" onclick="event.stopPropagation(); app.clearFile('${portalKey}')" title="Remove attached file">✕</button>
            `;
        }

        this.setCornerStatus("ready", `Attached: ${file.name}`);
    }

    clearFile(portalKey) {
        this.uploadedFiles[portalKey] = null;
        const cap = portalKey.charAt(0).toUpperCase() + portalKey.slice(1);
        const input = document.getElementById(`input${cap}`);
        if (input) input.value = "";

        const statusEl = document.getElementById(`status${cap}`);
        if (statusEl) {
            statusEl.className = 'portal-file-status';
            statusEl.innerHTML = `
                <div class="status-left-wrap">
                    <span class="status-indicator-dot"></span>
                    <span class="status-indicator-text">No document attached</span>
                </div>
            `;
        }
    }

    async quickFillSample(type) {
        this.setCornerStatus("ready", `Loading sample ${type} documents...`);
        const filesToLoad = type === 'genuine' ? [
            { key: 'consent', url: '/api/download-doc/consent_forms/real_consent_form_Apex_Dynamics.pdf', name: 'real_consent_form.pdf' },
            { key: 'msme', url: '/api/download-doc/msme_certificates/real_msme_certificate_Apex_Dynamics.pdf', name: 'real_msme_certificate.pdf' },
            { key: 'bank', url: '/api/download-doc/bank_statements/real_bank_statement_HDFC_Apex_Dynamics.pdf', name: 'real_bank_statement.pdf' }
        ] : [
            { key: 'consent', url: '/api/download-doc/consent_forms/fake_consent_form_Expired_Revoked.pdf', name: 'fake_consent_form.pdf' },
            { key: 'msme', url: '/api/download-doc/msme_certificates/fake_msme_certificate_Suspended_Entity.pdf', name: 'fake_msme_certificate.pdf' },
            { key: 'bank', url: '/api/download-doc/bank_statements/fake_bank_statement_Forged_Inflows.pdf', name: 'fake_bank_statement.pdf' }
        ];

        for (const item of filesToLoad) {
            try {
                const res = await fetch(item.url);
                const blob = await res.blob();
                const file = new File([blob], item.name, { type: blob.type || 'application/pdf' });
                this.handleManualFile(item.key, file);
            } catch (err) {
                console.error("Failed to load sample " + item.name, err);
            }
        }
    }

    async runSimpleVerification() {
        if (this.isVerifying) return;

        const hasFiles = this.uploadedFiles.consent || this.uploadedFiles.msme || this.uploadedFiles.bank;
        if (!hasFiles) {
            alert("Please drag and drop at least one document (Consent Form, MSME Certificate, or Bank Statement) into the portals above.\n\nYou can download sample PDFs or the Fake PPT from the download bar.");
            return;
        }

        this.isVerifying = true;

        const btn = document.getElementById("btnVerify3");
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `Verifying Uploaded Documents with Agents...`;
        }
        this.setCornerStatus("verifying", "Cross-checking Portals with Agents...");

        try {
            const formData = new FormData();
            if (this.uploadedFiles.consent) formData.append("consent_file", this.uploadedFiles.consent);
            if (this.uploadedFiles.msme) formData.append("msme_file", this.uploadedFiles.msme);
            if (this.uploadedFiles.bank) formData.append("bank_file", this.uploadedFiles.bank);
            formData.append("applicant_id", "APP-001");

            const res = await fetch("/api/upload-3-portals", {
                method: "POST",
                body: formData
            });

            const data = await res.json();
            this.currentVerification = data.verification;
            this.renderVerificationResults(data);
            await this.loadAuditLogs();

        } catch (err) {
            console.error("Verification error", err);
            this.setCornerStatus("error", "Verification Error");
            alert("Error running verification across the 3 portals. Please check logs.");
        } finally {
            this.isVerifying = false;
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Re-Verify Documents Across All 3 Portals`;
            }
        }
    }

    async loadSampleLetters() {
        try {
            const res = await fetch("/api/sample-consent-letters");
            this.sampleLetters = await res.json();
            this.renderSampleChips();
        } catch (err) {
            console.error("Failed to load sample letters", err);
            document.getElementById("sampleChipsList").innerHTML = '<span class="empty-hint">Could not load sample letters.</span>';
        }
    }

    renderSampleChips() {
        const container = document.getElementById("sampleChipsList");
        if (!container) return;
        container.innerHTML = "";

        const tagMap = {
            "APP-001": { label: "Match", class: "tag-match" },
            "APP-002": { label: "Mismatch", class: "tag-mismatch" },
            "APP-003": { label: "Expired", class: "tag-expired" },
            "APP-004": { label: "Suspended", class: "tag-mismatch" },
            "APP-005": { label: "Match", class: "tag-match" },
            "APP-006": { label: "Match", class: "tag-match" },
            "APP-007": { label: "Mismatch", class: "tag-mismatch" }
        };

        this.sampleLetters.forEach(sample => {
            const chip = document.createElement("button");
            chip.type = "button";
            chip.className = `sample-chip ${sample.applicant_id === this.selectedApplicantId ? "active" : ""}`;
            chip.id = `sample-${sample.applicant_id}`;

            const tag = tagMap[sample.applicant_id] || { label: "Letter", class: "tag-match" };

            chip.innerHTML = `
                <span>${sample.business_name}</span>
                <span class="sample-chip-tag ${tag.class}">${tag.label}</span>
                <a href="${sample.pdf_url || `/api/sample-pdf/${sample.filename.replace('.txt', '.pdf')}`}" target="_blank" download title="Download Official PDF Consent Letter" class="btn-pdf-dl" onclick="event.stopPropagation()">📥 PDF</a>
            `;

            chip.addEventListener("click", () => this.selectSample(sample));
            container.appendChild(chip);
        });
    }

    selectSample(sample) {
        this.selectedApplicantId = sample.applicant_id;
        this.selectedLetterContent = sample.content;
        this.selectedFile = null; // Clear manual file upload

        document.querySelectorAll(".sample-chip").forEach(c => c.classList.remove("active"));
        const activeChip = document.getElementById(`sample-${sample.applicant_id}`);
        if (activeChip) activeChip.classList.add("active");

        // Update file box
        const fileBox = document.getElementById("selectedFileBox");
        if (fileBox) {
            fileBox.style.display = "block";
            document.getElementById("selectedFileName").textContent = sample.filename;
            document.getElementById("selectedFileMeta").textContent = `Borrower: ${sample.business_name} (${sample.outcome_desc})`;
            document.getElementById("letterTextContent").textContent = sample.content;
        }

        if (this.currentUser) {
            this.setCornerStatus("ready", `Ready: ${sample.business_name}`);
        }
    }

    handleFileSelected(file) {
        this.selectedFile = file;
        const isPdf = file.name.toLowerCase().endsWith(".pdf");

        const updatePreviewAndStatus = (textPreview, detected) => {
            document.querySelectorAll(".sample-chip").forEach(c => c.classList.remove("active"));
            const activeChip = document.getElementById(`sample-${this.selectedApplicantId}`);
            if (activeChip) activeChip.classList.add("active");

            const fileBox = document.getElementById("selectedFileBox");
            if (fileBox) {
                fileBox.style.display = "block";
                document.getElementById("selectedFileName").textContent = file.name;
                document.getElementById("selectedFileMeta").textContent = `Uploaded ${isPdf ? 'Official PDF' : 'File'} • Borrower: ${detected}`;
                document.getElementById("letterTextContent").textContent = textPreview;
            }

            if (this.currentUser) {
                this.setCornerStatus("ready", `Loaded: ${file.name}`);
            }
        };

        if (isPdf) {
            // Check filename first for applicant ID
            let detected = "Custom PDF Borrower Letter";
            const fname = file.name.toUpperCase();
            if (/APP-001|APEX/i.test(fname)) {
                this.selectedApplicantId = "APP-001";
                detected = "Apex Dynamics Enterprises";
            } else if (/APP-002|VERTEX/i.test(fname)) {
                this.selectedApplicantId = "APP-002";
                detected = "Vertex Solaria Energy Pvt Ltd";
            } else if (/APP-003|QUANTUM/i.test(fname)) {
                this.selectedApplicantId = "APP-003";
                detected = "Quantum Logistics India Ltd";
            } else if (/APP-004|BLUESKY/i.test(fname)) {
                this.selectedApplicantId = "APP-004";
                detected = "BlueSky Innovations Tech LLP";
            } else if (/APP-005|STARLIGHT/i.test(fname)) {
                this.selectedApplicantId = "APP-005";
                detected = "Starlight Artisan Bakery & Foods";
            } else if (/APP-006|MILAN/i.test(fname)) {
                this.selectedApplicantId = "APP-006";
                detected = "Milan Marbles & Granites LLP";
            } else if (/APP-007|PKM/i.test(fname)) {
                this.selectedApplicantId = "APP-007";
                detected = "PKM Constructions & Infra Ltd";
            } else {
                this.selectedApplicantId = "APP-001";
            }

            const previewNote = `================================================================================
OFFICIAL PDF BORROWER CONSENT & 4-STEP VERIFICATION LETTER
================================================================================
File: ${file.name}
Size: ${(file.size / 1024).toFixed(1)} KB
Detected Borrower: ${detected} (${this.selectedApplicantId})
Status: Ready for Multi-Agent A2A Institutional Verification.

The system will parse this binary PDF directly to verify:
1. Digital Security Token (The Key)
2. MSME Udyam Certificate (Port 8002)
3. GST Returns (Port 8001 - Sensitive Invoices Protected)
4. Bank Statements (Port 8003 - Solvency & Cash Flow)
================================================================================`;
            this.selectedLetterContent = previewNote;
            updatePreviewAndStatus(previewNote, detected);

        } else {
            const reader = new FileReader();
            reader.onload = (e) => {
                this.selectedLetterContent = e.target.result;
                const text = this.selectedLetterContent;
                let detected = "Custom Borrower Letter";
                if (/APP-001|Apex Dynamics/i.test(text)) {
                    this.selectedApplicantId = "APP-001";
                    detected = "Apex Dynamics Enterprises";
                } else if (/APP-002|Vertex Solaria/i.test(text)) {
                    this.selectedApplicantId = "APP-002";
                    detected = "Vertex Solaria Energy Pvt Ltd";
                } else if (/APP-003|Quantum Logistics/i.test(text)) {
                    this.selectedApplicantId = "APP-003";
                    detected = "Quantum Logistics India Ltd";
                } else if (/APP-004|BlueSky/i.test(text)) {
                    this.selectedApplicantId = "APP-004";
                    detected = "BlueSky Innovations Tech LLP";
                } else if (/APP-005|Starlight/i.test(text)) {
                    this.selectedApplicantId = "APP-005";
                    detected = "Starlight Artisan Bakery";
                } else if (/APP-006|Milan Marbles/i.test(text)) {
                    this.selectedApplicantId = "APP-006";
                    detected = "Milan Marbles & Granites LLP";
                } else if (/APP-007|PKM Constructions|PKM/i.test(text)) {
                    this.selectedApplicantId = "APP-007";
                    detected = "PKM Constructions & Infra Ltd";
                } else {
                    this.selectedApplicantId = "APP-001";
                }
                updatePreviewAndStatus(this.selectedLetterContent, detected);
            };
            reader.readAsText(file);
        }
    }

    async runVerification() {
        if (this.isVerifying) return;
        this.isVerifying = true;

        const btn = document.getElementById("btnStartVerify");
        btn.disabled = true;
        btn.innerHTML = `Checking with agents...`;

        // Small corner status indicator
        this.setCornerStatus("verifying", "Verifying document with agents...");

        try {
            let res;
            if (this.selectedFile) {
                // Upload binary file directly (supports PDF, TXT, JSON)
                const formData = new FormData();
                formData.append("file", this.selectedFile);
                if (this.selectedApplicantId) {
                    formData.append("applicant_id", this.selectedApplicantId);
                }
                res = await fetch("/api/upload-consent", {
                    method: "POST",
                    body: formData
                });
            } else {
                const payload = {
                    file_content: this.selectedLetterContent,
                    filename: document.getElementById("selectedFileName").textContent || "consent_letter.txt",
                    applicant_id: this.selectedApplicantId
                };

                res = await fetch("/api/upload-consent-json", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });
            }

            const data = await res.json();
            this.currentVerification = data.verification;

            // Render Results Downside
            this.renderVerificationResults(data);
            await this.loadAuditLogs();

        } catch (err) {
            console.error("Verification error", err);
            this.setCornerStatus("error", "Verification Error");
            alert("Error running verification. Please ensure the agent backend is running.");
        } finally {
            this.isVerifying = false;
            btn.disabled = false;
            btn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Re-Verify Consent Letter`;
        }
    }

    renderVerificationResults(data) {
        const ver = data.verification;
        const app = data.applicant || {};
        const mismatches = ver.mismatches || [];
        const isExpired = mismatches.some(m => m.category === "CONSENT_AUTHORIZATION_FAILURE");
        const hasMismatches = mismatches.length > 0;

        // Reveal downside results section
        const resultsSection = document.getElementById("resultsSection");
        resultsSection.style.display = "block";

        // Scroll to results smoothly
        resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });

        // Update Corner Status (Small top right)
        if (isExpired) {
            this.setCornerStatus("error", "Consent Expired");
        } else if (hasMismatches) {
            this.setCornerStatus("mismatch", "Mismatch Found");
        } else {
            this.setCornerStatus("match", "All Records Verified");
        }

        // 1. Update "Can I approve this loan?" Big Verdict Box
        const verdictBox = document.getElementById("verdictBox");
        const verdictIcon = document.getElementById("verdictIcon");
        const verdictAnswer = document.getElementById("verdictAnswer");
        const verdictExplanation = document.getElementById("verdictExplanation");
        const verdictBadge = document.getElementById("verdictBadge");

        if (isExpired) {
            verdictBox.className = "approval-verdict-box verdict-box-expired";
            verdictIcon.textContent = "⚠️";
            verdictAnswer.textContent = "CANNOT APPROVE — Consent Authorization Expired";
            verdictExplanation.textContent = "The borrower's consent letter has expired or was revoked. External authorities refused access to records. Request an updated consent letter.";
            verdictBadge.textContent = "CONSENT EXPIRED";
        } else if (hasMismatches) {
            verdictBox.className = "approval-verdict-box verdict-box-mismatch";
            verdictIcon.textContent = "❌";
            verdictAnswer.textContent = "DO NOT APPROVE YET — Information Mismatches Found";
            verdictExplanation.textContent = `The details provided by ${app.business_name} do NOT match official records. Found ${mismatches.length} discrepancy between stated claims and certified records.`;
            verdictBadge.textContent = "MISMATCH DETECTED";
        } else {
            verdictBox.className = "approval-verdict-box verdict-box-match";
            verdictIcon.textContent = "✅";
            verdictAnswer.textContent = "SAFE TO APPROVE — All Information Matches";
            verdictExplanation.textContent = `All details submitted by ${app.business_name} have been corroborated with official Tax, State Registry, and CPA records with zero discrepancies.`;
            verdictBadge.textContent = "CLEAN MATCH";
        }

        // 2. Render Information Match Breakdown Cards
        this.renderChecksGrid(ver, app);

        // 3. Pre-populate Loan Officer Form (Easy, simple options)
        this.populateOfficerForm(ver, app);

        // 4. Update Technical Output
        document.getElementById("techJsonOutput").textContent = JSON.stringify(ver, null, 2);
    }

    renderChecksGrid(ver, app) {
        const grid = document.getElementById("checksGrid");
        const collected = ver.collected_artifacts || {};
        const mismatches = ver.mismatches || [];

        const consentFailure = mismatches.find(m => m.category === "CONSENT_AUTHORIZATION_FAILURE");
        const revMismatch = mismatches.find(m => m.category === "INCOME_INFLATION");
        const regMismatch = mismatches.find(m => m.category === "ENTITY_STATUS_MISMATCH");
        const idMismatch = mismatches.find(m => m.category === "IDENTITY_REGISTRATION_MISMATCH");
        const cpaMismatch = mismatches.find(m => m.category === "SOLVENCY_CASHFLOW_MISMATCH");
        const taxLien = mismatches.find(m => m.category === "TAX_LIEN");

        const taxInfo = collected.TaxRecordsOffice || {};
        const taxArt = (taxInfo.artifacts && taxInfo.artifacts[0] && taxInfo.artifacts[0].data) || {};

        const regInfo = collected.CompanyRegistry || {};
        const regArt = (regInfo.artifacts && regInfo.artifacts[0] && regInfo.artifacts[0].data) || {};

        const cpaInfo = collected.AccountantsFirm || {};
        const cpaArt = (cpaInfo.artifacts && cpaInfo.artifacts[0] && cpaInfo.artifacts[0].data) || {};

        // -------------------------------------------------------------
        // Step 1: The Digital Security Token (The Key)
        // -------------------------------------------------------------
        let tokenCard = "";
        const tokenStr = app.consent_token || "";
        const tokenShort = tokenStr.length > 28 ? tokenStr.substring(0, 24) + "..." : tokenStr;
        if (consentFailure) {
            tokenCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🔑 1. Digital Security Token (The Key)</span>
                        <span class="match-pill pill-blocked">Revoked / Expired</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Token Format:</span><span class="compare-val" style="color:#d97706;">${tokenShort || "CNS-EXPIRED"}</span></div>
                        <div class="compare-row"><span class="compare-label">Legal Authority:</span><span class="compare-val" style="color:#dc2626;">Access Denied</span></div>
                        <div class="compare-row"><span class="compare-label">Status:</span><span class="compare-val" style="color:#dc2626;">Refused by Authorities</span></div>
                    </div>
                    <p class="check-explanation"><strong>Authorization Blocked:</strong> Digital security token has expired or been revoked. External authorities refused access to records.</p>
                </div>
            `;
        } else {
            tokenCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🔑 1. Digital Security Token (The Key)</span>
                        <span class="match-pill pill-match">Authorized</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Token ID:</span><span class="compare-val">${tokenShort || "CNS-VALID"}</span></div>
                        <div class="compare-row"><span class="compare-label">Scopes Granted:</span><span class="compare-val">tax + msme + banking</span></div>
                        <div class="compare-row"><span class="compare-label">Legal Status:</span><span class="compare-val" style="color:#16a34a;">Valid & Cryptographically Bound</span></div>
                    </div>
                    <p class="check-explanation">Acts as digital signature giving system legal authority to fetch tax, business, and banking records safely without data tampering.</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 2: The MSME Certificate (The Legal Identity - Port 8002)
        // -------------------------------------------------------------
        let msmeCard = "";
        const udyamNo = regArt.udyam_number_verified || app.msme_udyam_number || app.registration_number || "UDYAM-REG";
        const entType = regArt.enterprise_type ? `${regArt.enterprise_type} (${regArt.major_activity || 'Enterprise'})` : "MSME Registered";
        if (consentFailure) {
            msmeCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏢 2. MSME Certificate (Port 8002)</span>
                        <span class="match-pill pill-blocked">Blocked</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Udyam Number:</span><span class="compare-val">${udyamNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Ministry Registry:</span><span class="compare-val">Refused (No Consent)</span></div>
                    </div>
                    <p class="check-explanation">Udyam registry access blocked due to expired digital consent token.</p>
                </div>
            `;
        } else if (regMismatch) {
            msmeCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏢 2. MSME Certificate (Port 8002)</span>
                        <span class="match-pill pill-mismatch">Suspended</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Udyam Number:</span><span class="compare-val">${udyamNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Claimed Standing:</span><span class="compare-val">Active Enterprise</span></div>
                        <div class="compare-row"><span class="compare-label">Udyam Registry:</span><span class="compare-val" style="color:#dc2626;">${regArt.status || "SUSPENDED"} (${regArt.standing || "Delinquent"})</span></div>
                    </div>
                    <p class="check-explanation"><strong>Discrepancy:</strong> Ministry of MSME records prove enterprise certificate is suspended or delinquent.</p>
                </div>
            `;
        } else {
            msmeCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏢 2. MSME Certificate (Port 8002)</span>
                        <span class="match-pill pill-match">Good Standing</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Udyam Number:</span><span class="compare-val">${udyamNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Enterprise Type:</span><span class="compare-val">${entType}</span></div>
                        <div class="compare-row"><span class="compare-label">Charter Standing:</span><span class="compare-val" style="color:#16a34a;">ACTIVE (Good Standing)</span></div>
                    </div>
                    <p class="check-explanation">Officially verified with Ministry of MSME Udyam Registry as an active legitimate enterprise.</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 3: The GST Number (The Revenue Tracker - Port 8001)
        // -------------------------------------------------------------
        let gstCard = "";
        const gstinNo = taxArt.gstin_verified || app.gstin || app.tax_id || "GSTIN";
        const gstSalesVal = taxArt.reported_annual_gst_sales || 0;
        const gstBracketStr = taxArt.disclosed_revenue_bracket || "Turnover Bracket";
        if (consentFailure) {
            gstCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">📊 3. GST Number (Port 8001)</span>
                        <span class="match-pill pill-blocked">Blocked</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">GSTIN:</span><span class="compare-val">${gstinNo}</span></div>
                        <div class="compare-row"><span class="compare-label">GST Portal:</span><span class="compare-val">Refused (No Consent)</span></div>
                    </div>
                    <p class="check-explanation">Tax Records Office refused access due to missing or expired digital consent token.</p>
                </div>
            `;
        } else if (revMismatch) {
            gstCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">📊 3. GST Number (Port 8001)</span>
                        <span class="match-pill pill-mismatch">Mismatch</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">GSTIN:</span><span class="compare-val">${gstinNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Claimed Sales:</span><span class="compare-val">₹${(app.stated_annual_revenue || 0).toLocaleString('en-IN')}</span></div>
                        <div class="compare-row"><span class="compare-label">Official GST Sales:</span><span class="compare-val" style="color:#dc2626;">₹${gstSalesVal.toLocaleString('en-IN')} (${gstBracketStr})</span></div>
                    </div>
                    <p class="check-explanation"><strong>Discrepancy:</strong> Official GSTR-3B filings reveal sales turnover is substantially lower than declared on application. Sensitive invoices protected.</p>
                </div>
            `;
        } else {
            gstCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">📊 3. GST Number (Port 8001)</span>
                        <span class="match-pill pill-match">Match</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">GSTIN:</span><span class="compare-val">${gstinNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Filing Status:</span><span class="compare-val" style="color:#16a34a;">GSTR-3B & GSTR-1 Current</span></div>
                        <div class="compare-row"><span class="compare-label">Verified Sales:</span><span class="compare-val" style="color:#16a34a;">₹${gstSalesVal.toLocaleString('en-IN')} (${gstBracketStr})</span></div>
                    </div>
                    <p class="check-explanation">Official GST return filings corroborate claimed sales turnover. Confidential B2B invoices withheld under selective disclosure.</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 4: The Bank Statements (The Reality Check - Port 8003)
        // -------------------------------------------------------------
        let bankCard = "";
        const bankName = cpaArt.bank_name || app.bank_name || "Commercial Bank";
        const maskedAcc = cpaArt.account_number_masked || "XXXX-BANK";
        const bankCreditsVal = cpaArt.verified_bank_total_credits || 0;
        const bounces = cpaArt.inward_cheque_bounces || 0;
        if (consentFailure) {
            bankCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏦 4. Bank Statements (Port 8003)</span>
                        <span class="match-pill pill-blocked">Blocked</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Bank Institution:</span><span class="compare-val">${bankName}</span></div>
                        <div class="compare-row"><span class="compare-label">Bank Feed Status:</span><span class="compare-val">Refused (No Consent)</span></div>
                    </div>
                    <p class="check-explanation">Banking & CPA system access refused due to expired consent token.</p>
                </div>
            `;
        } else if (cpaMismatch || revMismatch) {
            bankCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏦 4. Bank Statements (Port 8003)</span>
                        <span class="match-pill pill-mismatch">${cpaMismatch ? "Solvency Risk" : "Mismatch"}</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Bank Account:</span><span class="compare-val">${bankName} (${maskedAcc})</span></div>
                        <div class="compare-row"><span class="compare-label">Verified Total Credits:</span><span class="compare-val" style="color:${revMismatch ? '#dc2626' : '#16a34a'};">₹${bankCreditsVal.toLocaleString('en-IN')}</span></div>
                        <div class="compare-row"><span class="compare-label">Cash Flow / Bounces:</span><span class="compare-val" style="color:${cpaMismatch ? '#dc2626' : '#16a34a'};">${cpaArt.operating_cash_flow || "NEGATIVE"}${bounces > 0 ? ` (${bounces} bounces)` : ''}</span></div>
                    </div>
                    <p class="check-explanation"><strong>Discrepancy:</strong> Bank statement credits and liquidity do NOT corroborate borrower claims. Raw transaction rows kept confidential.</p>
                </div>
            `;
        } else {
            bankCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏦 4. Bank Statements (Port 8003)</span>
                        <span class="match-pill pill-match">Match</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Bank Account:</span><span class="compare-val">${bankName} (${maskedAcc})</span></div>
                        <div class="compare-row"><span class="compare-label">Verified Total Credits:</span><span class="compare-val" style="color:#16a34a;">₹${bankCreditsVal.toLocaleString('en-IN')}</span></div>
                        <div class="compare-row"><span class="compare-label">Cash Flow Solvency:</span><span class="compare-val" style="color:#16a34a;">POSITIVE (${cpaArt.cpa_opinion || 'Clean Audit'})</span></div>
                    </div>
                    <p class="check-explanation">Verified certified bank statement inflows and positive operating liquidity. Raw itemized ledger lines withheld.</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 5: 🕵️‍♂️ The Consistency Agent's Final Test
        // -------------------------------------------------------------
        let finalTestCard = "";
        const revMatchPassed = !revMismatch && !consentFailure;
        const idMatchPassed = !idMismatch && !regMismatch && !consentFailure;

        finalTestCard = `
            <div class="check-card" style="grid-column: 1 / -1; background: #fdfefe; border: 1.5px solid ${revMatchPassed && idMatchPassed ? '#22c55e' : consentFailure ? '#eab308' : '#ef4444'};">
                <div class="check-card-header">
                    <span class="check-card-title" style="font-size: 0.95rem;">🕵️‍♂️ The Consistency Agent's Final Test (Cross-Referencing)</span>
                    <span class="match-pill ${revMatchPassed && idMatchPassed ? 'pill-match' : consentFailure ? 'pill-blocked' : 'pill-mismatch'}">
                        ${revMatchPassed && idMatchPassed ? 'All Cross-Tests Passed' : consentFailure ? 'Consent Blocked' : 'Discrepancy Flagged'}
                    </span>
                </div>
                <div class="check-comparison" style="background: #ffffff;">
                    <div class="compare-row">
                        <span class="compare-label"><strong>• The Revenue Match:</strong> Money in Bank Statements vs Sales on GST Returns</span>
                        <span class="compare-val" style="color: ${revMatchPassed ? '#16a34a' : '#dc2626'};">
                            ${revMatchPassed ? '✓ Corroborated: Bank Inflows match GST Returns' : '✕ MISMATCH: Bank Inflows do NOT support claimed GST sales'}
                        </span>
                    </div>
                    <div class="compare-row">
                        <span class="compare-label"><strong>• The Identity Match:</strong> Same Legal Business Name on GST & MSME Certificate</span>
                        <span class="compare-val" style="color: ${idMatchPassed ? '#16a34a' : '#dc2626'};">
                            ${idMatchPassed ? '✓ Corroborated: GSTIN and MSME Certificate match exact entity' : '✕ MISMATCH: Legal Identity mismatch or suspended MSME registration'}
                        </span>
                    </div>
                </div>
                <p class="check-explanation" style="margin-top: 4px;">
                    ${revMatchPassed && idMatchPassed ?
                        'Cross-referencing complete: Real money flowing into bank accounts corroborates declared GST turnover, and the MSME legal identity is officially active in good standing.' :
                        consentFailure ?
                        'Cannot complete cross-referencing because external authorities refused record retrieval due to expired/revoked digital consent.' :
                        'Cross-referencing failed: The Consistency Agent detected discrepancies between claimed revenue, certified bank deposits, and government registrations.'
                    }
                </p>
            </div>
        `;

        grid.innerHTML = tokenCard + msmeCard + gstCard + bankCard + finalTestCard;
    }

    populateOfficerForm(ver, app) {
        const mismatches = ver.mismatches || [];
        const radios = document.getElementsByName("officerChoice");
        const notesInput = document.getElementById("officerNotes");
        const officerNameInput = document.getElementById("officerName");

        // Set officer name from session if available
        if (this.currentUser && officerNameInput) {
            officerNameInput.value = this.currentUser.full_name || "Loan Officer Sarah Chen";
        }

        if (mismatches.length > 0) {
            const hasCritical = mismatches.some(m => m.severity === "CRITICAL");
            if (hasCritical) {
                radios.forEach(r => { if (r.value === "REJECT") r.checked = true; });
                notesInput.value = `Recommend Rejection: ${mismatches[0].explanation}`;
            } else {
                radios.forEach(r => { if (r.value === "REQUEST_MANUAL_AUDIT") r.checked = true; });
                notesInput.value = `Need clarification from borrower: ${mismatches[0].explanation}`;
            }
        } else {
            radios.forEach(r => { if (r.value === "APPROVE") r.checked = true; });
            notesInput.value = "All records verified with Tax Office, State Registrar, and CPA. Approved.";
        }
    }

    async submitDecision() {
        const radios = document.getElementsByName("officerChoice");
        let decision = "REQUEST_MANUAL_AUDIT";
        radios.forEach(r => { if (r.checked) decision = r.value; });

        const officerName = document.getElementById("officerName").value || (this.currentUser?.full_name) || "Loan Officer";
        const notes = document.getElementById("officerNotes").value || "Credit decision recorded";

        const payload = {
            applicant_id: this.selectedApplicantId,
            decision: decision,
            officer_name: officerName,
            notes: notes
        };

        const btn = document.getElementById("btnSaveDecision");
        btn.disabled = true;
        btn.textContent = "Saving...";

        try {
            const res = await fetch("/api/officer-decision", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (res.ok) {
                const toast = document.getElementById("saveToast");
                toast.style.display = "block";
                setTimeout(() => { toast.style.display = "none"; }, 3500);

                await this.loadAuditLogs();
            }
        } catch (err) {
            console.error("Failed to submit decision", err);
            alert("Error saving officer decision.");
        } finally {
            btn.disabled = false;
            btn.textContent = "Save Decision";
        }
    }

    async loadAuditLogs() {
        try {
            const res = await fetch("/api/audit-logs");
            const logs = await res.json();
            this.renderAuditLogs(logs);
        } catch (err) {
            console.error("Failed to load audit logs", err);
        }
    }

    renderAuditLogs(logs) {
        const container = document.getElementById("historyList");
        if (!container) return;
        const officerLogs = (logs || []).filter(l => l.type === "LOAN_OFFICER_DECISION");

        if (officerLogs.length === 0) {
            container.innerHTML = '<div class="empty-hint">No decisions recorded yet.</div>';
            return;
        }

        container.innerHTML = officerLogs.slice(0, 5).map(l => {
            let pillClass = "history-pill-audit";
            let pillText = "Review";
            if (l.decision === "APPROVE") {
                pillClass = "history-pill-approve";
                pillText = "Approved";
            } else if (l.decision === "REJECT") {
                pillClass = "history-pill-reject";
                pillText = "Rejected";
            }

            const timeStr = new Date(l.timestamp * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

            return `
                <div class="history-item">
                    <div>
                        <span class="history-app-info">${l.business_name || l.applicant_id}</span>
                        <span class="history-notes">• ${l.officer_name}: "${l.notes.substring(0, 70)}"</span>
                    </div>
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span style="font-size: 0.72rem; color: #94a3b8;">${timeStr}</span>
                        <span class="history-pill ${pillClass}">${pillText}</span>
                    </div>
                </div>
            `;
        }).join("");
    }

    async loadAgentCards() {
        try {
            const res = await fetch("/api/agent-cards");
            const cards = await res.json();
            const row = document.getElementById("techAgentsRow");
            if (!row) return;

            row.innerHTML = Object.entries(cards).map(([key, card]) => `
                <div class="tech-agent-card">
                    <div class="tech-agent-name">${card.name}</div>
                    <div class="tech-agent-desc">Status: Online • Endpoint: ${card.endpoints?.tasks || "/a2a/tasks"}</div>
                </div>
            `).join("");
        } catch (err) {
            console.warn("Agent cards not loaded yet", err);
        }
    }
}

let app;
function initApp() {
    if (!window.app) {
        app = new LoanVerificationApp();
        window.app = app;
    }
}

if (document.readyState === "loading") {
    window.addEventListener("DOMContentLoaded", initApp);
} else {
    initApp();
}
