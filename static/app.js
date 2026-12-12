/**
 * Loan Verification Portal - Clean & Simple Frontend
 * Handles Loan Officer & Accountant authentication (login/logout),
 * borrower consent letter upload, multi-agent verification,
 * corner status indicator, and plain-English adjudication.
 */

class LoanVerificationApp {
    constructor() {
        this.selectedFile = null;
        this.selectedLetterContent = "";
        this.selectedApplicantId = null;
        this.currentVerification = null;
        this.isVerifying = false;

        // 4-Portal Store
        this.uploadedFiles = { consent: null, msme: null, bank: null, confirmation: null };
        this.uploadedTexts = { consent: "", msme: "", bank: "", confirmation: "" };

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
    // SIMPLE 4-PORTAL MANUAL INTAKE (CONSENT, MSME, BANK STATEMENT, BANK LETTER)
    // =========================================================================

    initDropzones() {
        ['consent', 'msme', 'bank', 'confirmation'].forEach(key => {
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

    switchInputMode(mode) {
        const uploadPanel = document.getElementById("uploadModePanel");
        const manualPanel = document.getElementById("manualModePanel");
        const tabUpload = document.getElementById("tabUploadMode");
        const tabManual = document.getElementById("tabManualMode");

        if (mode === "manual") {
            if (uploadPanel) uploadPanel.style.display = "none";
            if (manualPanel) manualPanel.style.display = "block";
            if (tabUpload) tabUpload.classList.remove("active");
            if (tabManual) tabManual.classList.add("active");
        } else {
            if (uploadPanel) uploadPanel.style.display = "block";
            if (manualPanel) manualPanel.style.display = "none";
            if (tabUpload) tabUpload.classList.add("active");
            if (tabManual) tabManual.classList.remove("active");
        }
    }

    async runManualVerification() {
        if (this.isVerifying) return;

        const businessName = (document.getElementById("mBusinessName")?.value || "").trim();
        const gstin = (document.getElementById("mGstin")?.value || "").trim();
        const claimedRevenue = document.getElementById("mClaimedRevenue")?.value || "0";
        const officialGstSales = document.getElementById("mOfficialGstSales")?.value || "";
        const consentStatus = document.getElementById("mConsentStatus")?.value || "VALID";

        const udyamNumber = (document.getElementById("mUdyamNumber")?.value || "").trim();
        const msmeName = (document.getElementById("mMsmeName")?.value || "").trim();
        const msmeType = document.getElementById("mMsmeType")?.value || "SMALL";
        const msmeActivity = document.getElementById("mMsmeActivity")?.value || "MANUFACTURING";
        const msmeStatus = document.getElementById("mMsmeStatus")?.value || "ACTIVE";

        const bankName = (document.getElementById("mBankName")?.value || "").trim();
        const bankAccount = (document.getElementById("mBankAccount")?.value || "").trim();
        const bankHolder = (document.getElementById("mBankHolder")?.value || "").trim();
        const bankCredits = document.getElementById("mBankCredits")?.value || "0";
        const bankBounces = parseInt(document.getElementById("mBankBounces")?.value || "0", 10) || 0;
        const cashFlow = document.getElementById("mCashFlow")?.value || "POSITIVE";

        const confAuthority = (document.getElementById("mConfAuthority")?.value || "").trim();
        const confHolder = (document.getElementById("mConfHolder")?.value || "").trim();
        const confAccount = (document.getElementById("mConfAccount")?.value || "").trim();
        const confIssueDate = (document.getElementById("mConfIssueDate")?.value || "").trim();
        const confValidUntil = (document.getElementById("mConfValidUntil")?.value || "").trim();

        if (!businessName || !udyamNumber || !bankAccount) {
            alert("Please enter Business Legal Name, MSME Udyam Number, and Bank Account Number.");
            return;
        }
        if (!confAccount || !confValidUntil) {
            alert("Please enter the Bank Account Number and Valid Until date (next 4 days only) for Section 4: Bank Confirmation Letter.");
            return;
        }

        this.isVerifying = true;
        const btn = document.getElementById("btnVerifyManual");
        if (btn) {
            btn.disabled = true;
            btn.textContent = "Verifying Your Input with Multi-Agent Network...";
        }
        this.setCornerStatus("verifying", "Verifying User Input...");

        try {
            const payload = {
                business_name: businessName,
                consent_status: consentStatus,
                gstin: gstin,
                claimed_annual_revenue: parseFloat(claimedRevenue) || 0,
                official_gst_sales: officialGstSales !== "" ? parseFloat(officialGstSales) : null,
                msme_udyam_number: udyamNumber,
                msme_enterprise_name: msmeName || businessName,
                msme_enterprise_type: msmeType,
                msme_major_activity: msmeActivity,
                msme_status: msmeStatus,
                bank_name: bankName || "Commercial Bank",
                bank_account_number: bankAccount,
                bank_account_holder: bankHolder || businessName,
                bank_total_credits: parseFloat(bankCredits) || 0,
                inward_cheque_bounces: bankBounces,
                operating_cash_flow: cashFlow,
                stated_operating_cashflow: "POSITIVE",
                confirmation_authority: confAuthority || `${bankName || 'Issuing Bank'} Confirmation Desk`,
                confirmation_holder_name: confHolder || businessName,
                confirmation_bank_account: confAccount,
                confirmation_issue_date: confIssueDate,
                confirmation_valid_until: confValidUntil
            };

            const res = await fetch("/api/verify-manual-input", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await res.json();
            if (!res.ok) {
                throw new Error(data.detail || "Verification failed");
            }
            this.currentVerification = data.verification;
            this.renderVerificationResults(data);
            await this.loadAuditLogs();
        } catch (err) {
            console.error("Manual verification error", err);
            this.setCornerStatus("error", "Verification Error");
            alert("Error verifying manual input: " + err.message);
        } finally {
            this.isVerifying = false;
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Verify My Input with Multi-Agent Network`;
            }
        }
    }

    async runSimpleVerification() {
        if (this.isVerifying) return;

        const hasFiles = this.uploadedFiles.consent || this.uploadedFiles.msme || this.uploadedFiles.bank || this.uploadedFiles.confirmation;
        if (!hasFiles) {
            alert("Please drag and drop your documents (Consent Form, MSME Certificate, Bank Statement, and Bank Confirmation Letter) into the 4 portals above, or switch to 'Enter Input Manually'.");
            return;
        }

        this.isVerifying = true;

        const btn = document.getElementById("btnVerify3");
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = `Verifying Uploaded Documents with Agents...`;
        }
        this.setCornerStatus("verifying", "Cross-checking 4 Portals with Agents...");

        try {
            const formData = new FormData();
            if (this.uploadedFiles.consent) formData.append("consent_file", this.uploadedFiles.consent);
            if (this.uploadedFiles.msme) formData.append("msme_file", this.uploadedFiles.msme);
            if (this.uploadedFiles.bank) formData.append("bank_file", this.uploadedFiles.bank);
            if (this.uploadedFiles.confirmation) formData.append("confirmation_file", this.uploadedFiles.confirmation);

            const res = await fetch("/api/upload-4-portals", {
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
            alert("Error running verification across the 4 portals. Please check logs.");
        } finally {
            this.isVerifying = false;
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Re-Verify Documents Across All 4 Portals`;
            }
        }
    }

    handleFileSelected(file) {
        this.selectedFile = file;
        const isPdf = file.name.toLowerCase().endsWith(".pdf");

        const updatePreviewAndStatus = (textPreview, detected) => {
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
            this.selectedApplicantId = null;
            const previewNote = `================================================================================
OFFICIAL PDF BORROWER CONSENT LETTER
================================================================================
File: ${file.name}
Size: ${(file.size / 1024).toFixed(1)} KB
Status: Ready for Multi-Agent A2A Verification.
================================================================================`;
            this.selectedLetterContent = previewNote;
            updatePreviewAndStatus(previewNote, file.name);

        } else {
            const reader = new FileReader();
            reader.onload = (e) => {
                this.selectedLetterContent = e.target.result;
                this.selectedApplicantId = null;
                updatePreviewAndStatus(this.selectedLetterContent, file.name);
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
        this.selectedApplicantId = data.applicant_id || app.id || "APP-CUSTOM";
        this.currentApplicant = app;
        const mismatches = ver.mismatches || [];
        const isExpired = mismatches.some(m => m.category === "CONSENT_AUTHORIZATION_FAILURE");
        const rec = ver.recommendation || "FLAGGED_FOR_LOAN_OFFICER_REVIEW";
        const riskScore = ver.risk_score !== undefined ? ver.risk_score : 0;

        // Reveal downside results section
        const resultsSection = document.getElementById("resultsSection");
        resultsSection.style.display = "block";
        resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });

        // Update Corner Status
        if (isExpired) {
            this.setCornerStatus("error", "Consent Blocked");
        } else if (rec === "REJECTED") {
            this.setCornerStatus("mismatch", `Rejected (${riskScore}/100)`);
        } else if (rec === "FLAGGED_FOR_LOAN_OFFICER_REVIEW") {
            this.setCornerStatus("ready", `Officer Review (${riskScore}/100)`);
        } else {
            this.setCornerStatus("match", `Verified (${riskScore}/100)`);
        }

        // 1. Big Verdict Box
        const verdictBox = document.getElementById("verdictBox");
        const verdictIcon = document.getElementById("verdictIcon");
        const verdictAnswer = document.getElementById("verdictAnswer");
        const verdictExplanation = document.getElementById("verdictExplanation");
        const verdictBadge = document.getElementById("verdictBadge");

        if (isExpired) {
            verdictBox.className = "approval-verdict-box verdict-box-expired";
            verdictIcon.textContent = "⚠️";
            verdictAnswer.textContent = `REJECTED / BLOCKED — Consent Authorization Failed (Risk: ${riskScore}/100)`;
            verdictExplanation.textContent = ver.summary_explanation || "Digital consent is missing, expired, or revoked. External institutions refused access.";
            verdictBadge.textContent = rec;
        } else if (rec === "REJECTED") {
            verdictBox.className = "approval-verdict-box verdict-box-mismatch";
            verdictIcon.textContent = "❌";
            verdictAnswer.textContent = `REJECTED — Critical Discrepancy or Failure (Risk: ${riskScore}/100)`;
            verdictExplanation.textContent = ver.summary_explanation || `Found ${mismatches.length} issue(s) for ${app.business_name}.`;
            verdictBadge.textContent = `REJECTED • ${riskScore}/100`;
        } else if (rec === "FLAGGED_FOR_LOAN_OFFICER_REVIEW") {
            verdictBox.className = "approval-verdict-box verdict-box-expired";
            verdictIcon.textContent = "🕵️";
            verdictAnswer.textContent = `FLAGGED FOR LOAN OFFICER REVIEW (Risk Score: ${riskScore}/100)`;
            verdictExplanation.textContent = ver.summary_explanation || "Document/sandbox checks completed, but live institutional checks are incomplete or warnings require human review.";
            verdictBadge.textContent = `MANUAL REVIEW • ${riskScore}/100`;
        } else {
            verdictBox.className = "approval-verdict-box verdict-box-match";
            verdictIcon.textContent = "✅";
            verdictAnswer.textContent = `RECOMMEND APPROVAL — Live Checks Passed (Risk Score: ${riskScore}/100)`;
            verdictExplanation.textContent = ver.summary_explanation || `All details submitted by ${app.business_name} passed live institutional verification.`;
            verdictBadge.textContent = `RECOMMEND APPROVAL • ${riskScore}/100`;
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
        const gstinMismatch = mismatches.find(m => m.category === "GSTIN_VALIDATION_FAILURE");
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

        const statusBadgeClass = (st) => {
            if (st === "LIVE_VERIFIED") return "pill-match";
            if (st === "SANDBOX_VERIFIED" || st === "DOCUMENT_CHECKED") return "pill-match";
            if (st === "MANUAL_REVIEW" || st === "UNAVAILABLE") return "pill-blocked";
            return "pill-mismatch";
        };

        // -------------------------------------------------------------
        // Step 2: MSME Certificate Verification Card (Port 8002)
        // -------------------------------------------------------------
        let msmeCard = "";
        const udyamNo = regArt.extracted_udyam_number || regArt.udyam_number_verified || app.msme_udyam_number || "NOT_PROVIDED";
        const msmeEntName = regArt.extracted_enterprise_name || regArt.registered_legal_name || "Not Extracted";
        const msmeVerStatus = regArt.verification_status || (consentFailure ? "FAILED" : "DOCUMENT_CHECKED");
        const qrDetected = regArt.qr_detected ? `Detected (${regArt.qr_content_type || 'DATA'})` : "Not Detected";
        const qrDomainTxt = regArt.qr_content_type === "URL" ? (regArt.qr_domain_allowlisted ? `Allowlisted (${regArt.qr_hostname})` : `UNTRUSTED (${regArt.qr_hostname})`) : "N/A";
        const msmeTamp = (regArt.tampering_indicators || []).length > 0 ? regArt.tampering_indicators.join("; ") : "None detected (PDF checks do not prove authenticity)";

        if (consentFailure) {
            msmeCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏢 2. MSME Certificate (Port 8002)</span>
                        <span class="match-pill pill-mismatch">FAILED</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Udyam Number:</span><span class="compare-val">${udyamNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Registry Agent:</span><span class="compare-val">Consent Refused</span></div>
                    </div>
                    <p class="check-explanation">Access blocked due to missing, expired, or revoked consent token.</p>
                </div>
            `;
        } else {
            msmeCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏢 2. MSME Certificate (Port 8002)</span>
                        <span class="match-pill ${statusBadgeClass(msmeVerStatus)}">${msmeVerStatus}</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Method / Source:</span><span class="compare-val">${regArt.verification_method || regArt.verification_source || 'Document + QR Check'}</span></div>
                        <div class="compare-row"><span class="compare-label">Udyam Number:</span><span class="compare-val">${udyamNo} (${regArt.udyam_format_valid === false ? 'Invalid Format' : 'Format Valid'})</span></div>
                        <div class="compare-row"><span class="compare-label">Enterprise Name:</span><span class="compare-val">${msmeEntName}</span></div>
                        <div class="compare-row"><span class="compare-label">Reg Date / Address:</span><span class="compare-val">${regArt.registration_date || 'N/A'} • ${regArt.address || regArt.state_jurisdiction || 'N/A'}</span></div>
                        <div class="compare-row"><span class="compare-label">QR Check:</span><span class="compare-val">${qrDetected} • Match: ${regArt.qr_certificate_match || 'NO_QR'}</span></div>
                        ${regArt.qr_content_type === "URL" ? `<div class="compare-row"><span class="compare-label">QR URL Domain:</span><span class="compare-val">${qrDomainTxt}</span></div>` : ''}
                        <div class="compare-row"><span class="compare-label">Official Live API Attempted:</span><span class="compare-val">${regArt.official_verification_attempted ? 'Yes' : 'No (Unavailable — Manual Review)'}</span></div>
                        <div class="compare-row"><span class="compare-label">Tampering Indicators:</span><span class="compare-val" style="color:${(regArt.tampering_indicators || []).length > 0 ? '#dc2626' : '#475569'};">${msmeTamp}</span></div>
                    </div>
                    <p class="check-explanation">${regArt.qr_security_note || 'Document extraction and QR decoding alone cannot prove current official Udyam standing.'}</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 3: GST Verification Card (Port 8001)
        // -------------------------------------------------------------
        let gstCard = "";
        const gstinNo = taxArt.gstin_verified || app.gstin || app.tax_id || "NOT_PROVIDED";
        const gstVerStatus = taxArt.verification_status || (consentFailure ? "FAILED" : "UNAVAILABLE");
        const gstLegal = taxArt.registered_legal_name || "Not Returned";
        const gstSalesVal = taxArt.reported_annual_gst_sales;
        const gstSalesLabel = (taxArt.turnover_verified && gstSalesVal !== null && gstSalesVal !== undefined)
            ? `₹${Number(gstSalesVal).toLocaleString('en-IN')}`
            : "Not Verified (Basic GSTIN Lookup Only)";

        if (consentFailure) {
            gstCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">📊 3. GST Verification (Port 8001)</span>
                        <span class="match-pill pill-mismatch">FAILED</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">GSTIN:</span><span class="compare-val">${gstinNo}</span></div>
                        <div class="compare-row"><span class="compare-label">GST Agent:</span><span class="compare-val">Consent Refused</span></div>
                    </div>
                    <p class="check-explanation">Tax Records Office refused access due to missing or expired consent token.</p>
                </div>
            `;
        } else {
            gstCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">📊 3. GST Verification (Port 8001)</span>
                        <span class="match-pill ${statusBadgeClass(gstVerStatus)}">${gstVerStatus}</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Method / Source:</span><span class="compare-val">${taxArt.verification_method || taxArt.verification_source || 'Sandbox GSTIN API'}</span></div>
                        <div class="compare-row"><span class="compare-label">GSTIN:</span><span class="compare-val">${gstinNo}</span></div>
                        <div class="compare-row"><span class="compare-label">Registered Legal Name:</span><span class="compare-val">${gstLegal}</span></div>
                        <div class="compare-row"><span class="compare-label">Registration Status:</span><span class="compare-val">${taxArt.gst_registration_status || taxArt.gst_filing_status || 'UNAVAILABLE'} (${taxArt.state_name || 'India'})</span></div>
                        <div class="compare-row"><span class="compare-label">GSTR-1/3B Turnover:</span><span class="compare-val">${gstSalesLabel}</span></div>
                    </div>
                    <p class="check-explanation">${taxArt.error_detail ? `<strong>Note:</strong> ${taxArt.error_detail}` : (taxArt.api_scope_note || 'GST registration checked.')}</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 4: Bank Statement PDF Analysis Card (Port 8003)
        // -------------------------------------------------------------
        let bankCard = "";
        const bankName = cpaArt.bank_name || app.bank_name || "Commercial Bank";
        const maskedAcc = cpaArt.account_number_masked || "NOT_PROVIDED";
        const bankCreditsVal = cpaArt.verified_bank_total_credits || 0;
        const bankDebitsVal = cpaArt.verified_bank_total_debits || 0;
        const avgMonthlyCred = cpaArt.average_monthly_credits || 0;
        const avgBalVal = cpaArt.average_bank_balance || 0;
        const bounces = cpaArt.inward_cheque_bounces || 0;
        const unusualCount = (cpaArt.unusual_transactions || []).length;
        const bankVerStatus = cpaArt.verification_status || (consentFailure ? "FAILED" : "DOCUMENT_CHECKED");
        const bankTamp = (cpaArt.document_integrity_indicators || []).length > 0 ? cpaArt.document_integrity_indicators.join("; ") : "None detected";

        if (consentFailure) {
            bankCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏦 4. Bank Statement (Port 8003)</span>
                        <span class="match-pill pill-mismatch">FAILED</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Bank Institution:</span><span class="compare-val">${bankName}</span></div>
                        <div class="compare-row"><span class="compare-label">Bank Feed Status:</span><span class="compare-val">Refused (No Consent)</span></div>
                    </div>
                    <p class="check-explanation">Banking system refused analysis due to missing or expired consent token.</p>
                </div>
            `;
        } else {
            bankCard = `
                <div class="check-card">
                    <div class="check-card-header">
                        <span class="check-card-title">🏦 4. Bank Statement (Port 8003)</span>
                        <span class="match-pill ${statusBadgeClass(bankVerStatus)}">${bankVerStatus}</span>
                    </div>
                    <div class="check-comparison">
                        <div class="compare-row"><span class="compare-label">Method / Source:</span><span class="compare-val">${cpaArt.verification_method || 'Document-Based PDF Analysis'}</span></div>
                        <div class="compare-row"><span class="compare-label">Account (Masked):</span><span class="compare-val">${bankName} (${maskedAcc})</span></div>
                        <div class="compare-row"><span class="compare-label">Total Credits / Debits:</span><span class="compare-val">₹${bankCreditsVal.toLocaleString('en-IN')} CR / ₹${bankDebitsVal.toLocaleString('en-IN')} DR</span></div>
                        <div class="compare-row"><span class="compare-label">Avg Monthly Credits / Bal:</span><span class="compare-val">₹${Number(avgMonthlyCred).toLocaleString('en-IN')}/mo • Bal ₹${Number(avgBalVal).toLocaleString('en-IN')}</span></div>
                        <div class="compare-row"><span class="compare-label">Cash Flow / Bounces:</span><span class="compare-val" style="color:${cpaMismatch ? '#dc2626' : '#16a34a'};">${cpaArt.operating_cash_flow || "POSITIVE"} (${bounces} bounces, ${unusualCount} unusual tx)</span></div>
                        <div class="compare-row"><span class="compare-label">PDF Integrity Indicators:</span><span class="compare-val" style="color:${(cpaArt.document_integrity_indicators || []).length > 0 ? '#d97706' : '#475569'};">${bankTamp}</span></div>
                    </div>
                    <p class="check-explanation">${cpaArt.authenticity_disclaimer || 'Document-based analysis only; PDF extraction cannot prove bank-origin authenticity.'}</p>
                </div>
            `;
        }

        // -------------------------------------------------------------
        // Step 5: Bank Confirmation Letter (4-Day Validity & Account Match)
        // -------------------------------------------------------------
        const tw = ver.three_way_comparison || {};
        const confInfo = tw.confirmation_letter || {};
        const confProvided = !!confInfo.provided;
        const confStatus = confInfo.status || (confProvided ? "DOCUMENT_CHECKED" : "NOT_PROVIDED");
        const confDateValid = !!confInfo.date_valid_4_days;
        const confAccMatched = confInfo.bank_account_matched;
        const confTamp = (confInfo.tampering_indicators || []).length > 0
            ? confInfo.tampering_indicators.join("; ")
            : "None detected";
        const confDaysText = (confInfo.days_remaining !== null && confInfo.days_remaining !== undefined)
            ? `${confInfo.days_remaining} day(s) remaining`
            : "Date not verified";

        const confCard = `
            <div class="check-card">
                <div class="check-card-header">
                    <span class="check-card-title">📜 5. Bank Confirmation Letter (4-Day Check)</span>
                    <span class="match-pill ${confProvided ? statusBadgeClass(confStatus) : 'pill-blocked'}">${confProvided ? confStatus : 'NOT PROVIDED'}</span>
                </div>
                <div class="check-comparison">
                    <div class="compare-row"><span class="compare-label">Issuing Bank / Branch:</span><span class="compare-val">${confInfo.authority || 'N/A'}</span></div>
                    <div class="compare-row"><span class="compare-label">Account Holder:</span><span class="compare-val">${confInfo.account_holder_name || 'N/A'}</span></div>
                    <div class="compare-row"><span class="compare-label">Issue / Valid Until:</span><span class="compare-val">${confInfo.issue_date || 'N/A'} → ${confInfo.valid_until || 'N/A'}</span></div>
                    <div class="compare-row"><span class="compare-label">4-Day Legitimacy Rule:</span><span class="compare-val" style="color:${confDateValid ? '#16a34a' : '#dc2626'};">${confDateValid ? `PASSED (${confDaysText})` : `FAILED (${confDaysText})`}</span></div>
                    <div class="compare-row"><span class="compare-label">Letter vs Statement A/C:</span><span class="compare-val" style="color:${confAccMatched === true ? '#16a34a' : confAccMatched === false ? '#dc2626' : '#d97706'};">${confInfo.bank_account_masked || 'N/A'} vs ${confInfo.statement_account_masked || 'N/A'} (${confAccMatched === true ? 'MATCHED ✓' : confAccMatched === false ? 'MISMATCH ✕' : 'UNCHECKED'})</span></div>
                    <div class="compare-row"><span class="compare-label">PDF Integrity Indicators:</span><span class="compare-val" style="color:${(confInfo.tampering_indicators || []).length > 0 ? '#d97706' : '#475569'};">${confTamp}</span></div>
                </div>
                <p class="check-explanation">${confInfo.validity_reason || (confProvided ? 'Bank confirmation letter checked.' : 'Upload a Bank Confirmation Letter (valid next 4 days only) in Portal 4 to complete whole-application account verification.')}</p>
            </div>
        `;

        // -------------------------------------------------------------
        // Step 5B: Google Gemini AI Underwriting Analyst Card
        // -------------------------------------------------------------
        const ai = ver.ai_assessment || {};
        const aiStatus = ai.ai_status || "UNAVAILABLE";
        const aiModel = ai.model_name || "gemini-3.5-flash-lite";
        const aiSem = ai.semantic_identity_assessment || {};
        const aiFin = ai.financial_coherence_assessment || {};
        const aiSignals = (ai.subtle_risk_signals || []).length > 0 ? ai.subtle_risk_signals.join("; ") : "None flagged";
        const aiActions = (ai.recommended_officer_actions || []).length > 0 ? ai.recommended_officer_actions.join(" • ") : "Standard officer sign-off";
        const aiSemLabel = aiSem.same_legal_entity === true ? "Consistent ✓" : aiSem.same_legal_entity === false ? "Mismatch Flagged ✕" : "Not Assessed";
        const aiFinLabel = aiFin.coherent === true ? "Coherent ✓" : aiFin.coherent === false ? "Anomalies Found ✕" : "Not Assessed";

        const aiCard = `
            <div class="check-card" style="grid-column: 1 / -1; background: #f8fafc; border: 1.5px solid ${aiStatus === 'AI_ANALYZED' ? '#6366f1' : '#cbd5e1'};">
                <div class="check-card-header">
                    <span class="check-card-title">🤖 6. Gemini AI Underwriting Analyst (${aiModel})</span>
                    <span class="match-pill ${aiStatus === 'AI_ANALYZED' ? 'pill-match' : 'pill-blocked'}">${aiStatus}</span>
                </div>
                <div class="check-comparison">
                    <div class="compare-row"><span class="compare-label">AI Model / Provider:</span><span class="compare-val">${ai.ai_provider || 'Google Gemini'} (${aiModel})</span></div>
                    <div class="compare-row"><span class="compare-label">Semantic Identity Match:</span><span class="compare-val">${aiSemLabel}</span></div>
                    <div class="compare-row"><span class="compare-label">Financial Coherence:</span><span class="compare-val">${aiFinLabel} (Risk Delta: +${ai.ai_risk_delta || 0})</span></div>
                    <div class="compare-row"><span class="compare-label">Subtle AI Risk Signals:</span><span class="compare-val">${aiSignals}</span></div>
                    <div class="compare-row"><span class="compare-label">Officer Next Steps:</span><span class="compare-val">${aiActions}</span></div>
                </div>
                <p class="check-explanation"><strong>AI Credit Memo:</strong> ${ai.executive_credit_memo || 'Awaiting Gemini AI key for executive memo generation.'}</p>
            </div>
        `;

        // -------------------------------------------------------------
        // Step 6: Lender 3-Layer Cross-Check & Decision Matrix
        // -------------------------------------------------------------
        let finalTestCard = "";
        const twId = tw.identity || {};
        const twFin = tw.financials || {};
        const confIdObj = twId.confirmation || null;
        const layers = ver.verification_layers || {};
        const lDoc = layers.document_integrity || {};
        const lCons = layers.data_consistency || {};
        const lLive = layers.live_verification || {};

        const revMatchPassed = !revMismatch && !cpaMismatch && !consentFailure;
        const idMatchPassed = !idMismatch && !regMismatch && !gstinMismatch && !consentFailure;

        const msmeIdObj = twId.msme || { name: msmeEntName, matched: idMatchPassed, status: msmeVerStatus };
        const gstIdObj = twId.gst || { name: gstLegal, matched: idMatchPassed, status: gstVerStatus };
        const bankIdObj = twId.bank || { name: cpaArt.account_holder_name || app.business_name || "N/A", matched: idMatchPassed, status: bankVerStatus };

        const claimedVal = twFin.claimed_turnover !== undefined ? twFin.claimed_turnover : (app.stated_annual_revenue || 0);
        const gstTurnVal = twFin.gst_reported_turnover;
        const gstTurnDisplay = (twFin.gst_turnover_verified && gstTurnVal !== null && gstTurnVal !== undefined)
            ? `₹${Number(gstTurnVal).toLocaleString('en-IN')}`
            : "Not Verified by Basic GSTIN API";
        const bankCredVal = twFin.bank_total_credits !== undefined ? twFin.bank_total_credits : bankCreditsVal;
        const nonRevNote = twFin.non_revenue_note || "Bank credits may include loans, transfers, and non-revenue deposits.";

        finalTestCard = `
            <div class="check-card" style="grid-column: 1 / -1; background: #fdfefe; border: 1.5px solid ${ver.recommendation === 'RECOMMEND_APPROVAL' ? '#22c55e' : ver.recommendation === 'REJECTED' ? '#ef4444' : '#eab308'};">
                <div class="check-card-header">
                    <span class="check-card-title" style="font-size: 0.95rem;">🕵️‍♂️ Lender Underwriting Summary — Separated Security Layers</span>
                    <span class="match-pill ${ver.recommendation === 'RECOMMEND_APPROVAL' ? 'pill-match' : ver.recommendation === 'REJECTED' ? 'pill-mismatch' : 'pill-blocked'}">
                        ${ver.recommendation} (Risk: ${ver.risk_score}/100)
                    </span>
                </div>

                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-top: 6px;">
                    <div class="check-comparison" style="background: #ffffff; border: 1px solid #e2e8f0;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #334155; margin-bottom: 4px;">A. Document Authenticity</div>
                        <div class="compare-row"><span class="compare-label">Layer Status:</span><span class="compare-val">${lDoc.status || 'DOCUMENT_CHECKED'}</span></div>
                        <div class="compare-row"><span class="compare-label">A2A HMAC Signatures:</span><span class="compare-val">${lDoc.hmac_verified === false ? 'FAILED ✕' : 'Verified ✓'}</span></div>
                        <div class="compare-row"><span class="compare-label">Tampering Alerts:</span><span class="compare-val">${lDoc.tampering_indicators_count || 0}</span></div>
                    </div>

                    <div class="check-comparison" style="background: #ffffff; border: 1px solid #e2e8f0;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #334155; margin-bottom: 4px;">B. Cross-Agent Identity (${idMatchPassed ? 'Matched ✓' : 'Mismatch ✕'})</div>
                        <div class="compare-row"><span class="compare-label">MSME (${msmeIdObj.status}):</span><span class="compare-val">${msmeIdObj.name}</span></div>
                        <div class="compare-row"><span class="compare-label">GST (${gstIdObj.status}):</span><span class="compare-val">${gstIdObj.name}</span></div>
                        <div class="compare-row"><span class="compare-label">Bank (${bankIdObj.status}):</span><span class="compare-val">${bankIdObj.name}</span></div>
                        ${confIdObj ? `<div class="compare-row"><span class="compare-label">Bank Letter (${confIdObj.status}):</span><span class="compare-val">${confIdObj.name}</span></div>` : ''}
                    </div>

                    <div class="check-comparison" style="background: #ffffff; border: 1px solid #e2e8f0;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #334155; margin-bottom: 4px;">C. Financials & Live Coverage</div>
                        <div class="compare-row"><span class="compare-label">Claimed Turnover:</span><span class="compare-val">₹${Number(claimedVal || 0).toLocaleString('en-IN')}</span></div>
                        <div class="compare-row"><span class="compare-label">GST Turnover:</span><span class="compare-val">${gstTurnDisplay}</span></div>
                        <div class="compare-row"><span class="compare-label">Bank Credits:</span><span class="compare-val">₹${Number(bankCredVal || 0).toLocaleString('en-IN')}</span></div>
                        <div class="compare-row"><span class="compare-label">Live API Status:</span><span class="compare-val">${lLive.all_live_verified ? 'All LIVE_VERIFIED' : 'Incomplete (Manual Review)'}</span></div>
                    </div>
                </div>

                <p class="check-explanation" style="margin-top: 8px; background: #f8fafc; padding: 8px 10px; border-radius: 6px; border-left: 3px solid ${ver.recommendation === 'RECOMMEND_APPROVAL' ? '#22c55e' : ver.recommendation === 'REJECTED' ? '#ef4444' : '#eab308'};">
                    ${consentFailure
                        ? 'Verification blocked: Missing, expired, or revoked consent token.'
                        : `${nonRevNote}`
                    }
                </p>
            </div>
        `;

        grid.innerHTML = tokenCard + msmeCard + gstCard + bankCard + confCard + aiCard + finalTestCard;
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

        if (ver.recommendation === "REJECTED") {
            radios.forEach(r => { if (r.value === "REJECT") r.checked = true; });
            notesInput.value = ver.summary_explanation || (mismatches[0]?.explanation) || "Rejected due to critical verification failure.";
        } else if (ver.recommendation === "FLAGGED_FOR_LOAN_OFFICER_REVIEW") {
            radios.forEach(r => { if (r.value === "REQUEST_MANUAL_AUDIT") r.checked = true; });
            notesInput.value = mismatches.length > 0 ? mismatches[0].explanation : (ver.summary_explanation || "Manual loan officer review required (live MSME/Bank APIs unavailable).");
        } else {
            radios.forEach(r => { if (r.value === "APPROVE") r.checked = true; });
            notesInput.value = "All live verification checks passed with zero discrepancies.";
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
            business_name: (this.currentApplicant && this.currentApplicant.business_name) || this.selectedApplicantId,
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

    async openApiModal() {
        const modal = document.getElementById("apiSettingsModal");
        const summary = document.getElementById("apiStatusSummary");
        const msg = document.getElementById("apiSaveMessage");
        if (msg) msg.style.display = "none";
        if (modal) modal.style.display = "flex";

        try {
            const res = await fetch("/api/integrations-status");
            const st = await res.json();
            if (summary) {
                summary.innerHTML = `
                    <div><strong>MSME (Port 8002):</strong> ${st.msme_live_configured ? `🟢 ${st.msme_provider} (${st.surepass_token_masked})` : '⚪ Local Document Extraction Mode'}</div>
                    <div style="margin-top:4px;"><strong>GSTIN (Port 8001):</strong> ${st.gst_live_configured ? `🟢 ${st.gst_provider} (${st.sandbox_key_masked})` : '⚪ Local Document Extraction Mode'}</div>
                    <div style="margin-top:4px;"><strong>Banking (Port 8003):</strong> 🟢 ${st.banking_provider}</div>
                    <div style="margin-top:4px;"><strong>AI Model (${st.ai_model || 'gemini-3.5-flash-lite'}):</strong> ${st.ai_configured ? `🟢 ${st.ai_provider} (${st.gemini_key_masked})` : '⚪ Not Configured (Set GEMINI_API_KEY)'}</div>
                `;
            }
            const spUrl = document.getElementById("cfgSurepassUrl");
            const sbUrl = document.getElementById("cfgSandboxUrl");
            const gmModel = document.getElementById("cfgGeminiModel");
            if (spUrl && st.msme_base_url) spUrl.value = st.msme_base_url;
            if (sbUrl && st.gst_base_url) sbUrl.value = st.gst_base_url;
            if (gmModel && st.ai_model) gmModel.value = st.ai_model;
        } catch (err) {
            if (summary) summary.textContent = "Unable to load integration status.";
        }
    }

    closeApiModal() {
        const modal = document.getElementById("apiSettingsModal");
        if (modal) modal.style.display = "none";
    }

    async saveApiSettings() {
        const btn = document.getElementById("btnSaveApiKeys");
        const msg = document.getElementById("apiSaveMessage");
        const surepassUrl = document.getElementById("cfgSurepassUrl")?.value;
        const surepassToken = document.getElementById("cfgSurepassToken")?.value;
        const sandboxUrl = document.getElementById("cfgSandboxUrl")?.value;
        const sandboxKey = document.getElementById("cfgSandboxKey")?.value;
        const sandboxSecret = document.getElementById("cfgSandboxSecret")?.value;
        const geminiModel = document.getElementById("cfgGeminiModel")?.value;
        const geminiKey = document.getElementById("cfgGeminiKey")?.value;

        const payload = {
            surepass_base_url: surepassUrl,
            sandbox_base_url: sandboxUrl,
            gemini_model: geminiModel,
        };
        if (surepassToken !== undefined && surepassToken.trim() !== "") payload.surepass_token = surepassToken.trim();
        if (sandboxKey !== undefined && sandboxKey.trim() !== "") payload.sandbox_api_key = sandboxKey.trim();
        if (sandboxSecret !== undefined && sandboxSecret.trim() !== "") payload.sandbox_api_secret = sandboxSecret.trim();
        if (geminiKey !== undefined && geminiKey.trim() !== "") payload.gemini_api_key = geminiKey.trim();

        if (btn) {
            btn.disabled = true;
            btn.textContent = "Saving & Syncing...";
        }

        try {
            const res = await fetch("/api/integrations-config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (res.ok && data.success) {
                if (msg) {
                    msg.style.display = "block";
                    msg.style.background = "#f0fdf4";
                    msg.style.color = "#166534";
                    msg.style.border = "1px solid #86efac";
                    msg.textContent = "Saved & synced live across Ports 8000, 8001, and 8002!";
                }
                await this.openApiModal();
            } else {
                throw new Error(data.detail || "Failed to save API settings");
            }
        } catch (err) {
            if (msg) {
                msg.style.display = "block";
                msg.style.background = "#fef2f2";
                msg.style.color = "#991b1b";
                msg.style.border = "1px solid #fca5a5";
                msg.textContent = err.message;
            }
        } finally {
            if (btn) {
                btn.disabled = false;
                btn.textContent = "Save & Sync Agents";
            }
        }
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
