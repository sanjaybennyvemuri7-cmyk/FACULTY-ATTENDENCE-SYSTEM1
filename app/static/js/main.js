
document.addEventListener("DOMContentLoaded", function () {

    // Mobile sidebar toggle
    const menuToggle = document.getElementById("menuToggle");
    const sidebar = document.getElementById("sidebar");
    const sidebarClose = document.getElementById("sidebarClose");
    const sidebarBackdrop = document.getElementById("sidebarBackdrop");

    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", function () {
            sidebar.classList.toggle("open");
            document.body.classList.toggle("menu-open");
        });
    }

    function closeSidebar() {
        sidebar?.classList.remove("open");
        document.body.classList.remove("menu-open");
    }

    sidebarClose?.addEventListener("click", closeSidebar);
    sidebarBackdrop?.addEventListener("click", closeSidebar);
    sidebar?.querySelectorAll(".nav-link").forEach(function (link) {
        link.addEventListener("click", closeSidebar);
    });

    // Display today's date
    const todayDate = document.getElementById("todayDate");

    if (todayDate) {
        todayDate.textContent = new Date().toLocaleDateString(
            "en-IN",
            {
                weekday: "long",
                year: "numeric",
                month: "long",
                day: "numeric"
            }
        );
    }

    // Live clock
    const liveClock = document.getElementById("liveClock");

    function updateClock() {
        if (liveClock) {
            liveClock.textContent = new Date().toLocaleTimeString(
                "en-IN",
                {
                    hour: "2-digit",
                    minute: "2-digit",
                    second: "2-digit",
                    hour12: true
                }
            );
        }
    }

    updateClock();
    setInterval(updateClock, 1000);

    const passwordInput = document.getElementById("password");
    const passwordToggle = document.getElementById("togglePassword");

    if (passwordInput && passwordToggle) {
        passwordToggle.addEventListener("click", function () {
            const isPassword = passwordInput.type === "password";
            passwordInput.type = isPassword ? "text" : "password";
            passwordToggle.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
        });
    }

    document.querySelectorAll(".demo-logins [data-email]").forEach(function (button) {
        button.addEventListener("click", function () {
            const emailInput = document.getElementById("email");
            if (emailInput) emailInput.value = button.dataset.email;
            if (passwordInput) passwordInput.value = button.dataset.password;
        });
    });

    const checkInForm = document.getElementById("checkInForm");
    const checkOutForm = document.getElementById("checkOutForm");
    const attendanceCard = document.querySelector(".attendance-action-card");
    const todayAttendanceDate = attendanceCard?.dataset.attendanceDate;

    function updateAttendanceHistory(checkIn, checkOut, attendanceStatus) {
        const tbody = document.querySelector("#attendance-history tbody");
        if (!tbody || !todayAttendanceDate) return;

        let row = Array.from(tbody.querySelectorAll("tr[data-attendance-date]"))
            .find(function (item) {
                return item.dataset.attendanceDate === todayAttendanceDate;
            });
        if (!row) {
            tbody.querySelector(".empty-state")?.closest("tr")?.remove();
            row = document.createElement("tr");
            row.dataset.attendanceDate = todayAttendanceDate;
            tbody.prepend(row);
        }

        const date = new Date(todayAttendanceDate + "T12:00:00").toLocaleDateString(
            "en-GB",
            { day: "2-digit", month: "short", year: "numeric" }
        );
        const statusCell = document.createElement("td");
        if (attendanceStatus) {
            const status = document.createElement("span");
            status.className = "status " + attendanceStatus.toLowerCase();
            status.textContent = attendanceStatus;
            statusCell.appendChild(status);
        }
        row.replaceChildren(
            ...[date, checkIn || "—", checkOut || "—"].map(function (value) {
                const cell = document.createElement("td");
                cell.textContent = value;
                return cell;
            }),
            statusCell
        );
    }

    function showAttendanceStatus(status, className) {
        const badge = document.getElementById("attendanceStatus");
        if (badge) {
            badge.textContent = status;
            badge.className = "attendance-status-badge " + className;
        }
    }

    if (checkInForm) {
        checkInForm.addEventListener("submit", function (event) {
            event.preventDefault();
            const button = checkInForm.querySelector("button");
            button.disabled = true;
            fetch("/api/attendance/check-in", {
                method: "POST",
                headers: { "Content-Type": "application/json" }
            })
                .then(readApiResponse)
                .then(function (result) {
                    const checkInValue = document.getElementById("checkInValue");
                    if (checkInValue) checkInValue.textContent = result.check_in;
                    const checkOutButton = checkOutForm?.querySelector("button");
                    if (checkOutButton) checkOutButton.disabled = false;
                    button.disabled = true;
                    showAttendanceStatus("Present", "is-present");
                    updateAttendanceHistory(result.check_in, "", "Present");
                    const help = document.getElementById("attendanceActionHelp");
                    if (help) help.textContent = "You are checked in. Select Check Out when leaving campus.";
                    showFormMessage(
                        document.getElementById("attendanceFeedback"),
                        result.message + ": Present at " + result.check_in,
                        true
                    );
                })
                .catch(function (error) {
                    button.disabled = false;
                    showFormMessage(document.getElementById("attendanceFeedback"), error.message);
                });
        });
    }

    if (checkOutForm) {
        checkOutForm.addEventListener("submit", function (event) {
            event.preventDefault();
            const checkInValue = document.getElementById("checkInValue")?.textContent;
            if (!checkInValue || checkInValue === "--:--") {
                showFormMessage(
                    document.getElementById("attendanceFeedback"),
                    "Check in before checking out."
                );
                return;
            }
            const button = checkOutForm.querySelector("button");
            button.disabled = true;
            fetch("/api/attendance/check-out", {
                method: "POST",
                headers: { "Content-Type": "application/json" }
            })
                .then(readApiResponse)
                .then(function (result) {
                    const checkOutValue = document.getElementById("checkOutValue");
                    if (checkOutValue) checkOutValue.textContent = result.check_out;
                    showAttendanceStatus("Present", "is-present");
                    updateAttendanceHistory(
                        document.getElementById("checkInValue")?.textContent,
                        result.check_out,
                        "Present"
                    );
                    button.disabled = true;
                    const help = document.getElementById("attendanceActionHelp");
                    if (help) help.textContent = "Your attendance is complete for today.";
                    showFormMessage(document.getElementById("attendanceFeedback"), result.message, true);
                })
                .catch(function (error) {
                    button.disabled = false;
                    showFormMessage(document.getElementById("attendanceFeedback"), error.message);
                });
        });
    }

    bindAccountForm("addFacultyForm", "/api/admin/faculty", "facultyFormFeedback");
    bindAccountForm("addHodForm", "/api/admin/hod", "hodFormFeedback");

    const profileDialog = document.getElementById("editProfileDialog");
    const editProfileForm = document.getElementById("editFacultyProfileForm");
    document.querySelectorAll(".edit-profile").forEach(function (button) {
        button.addEventListener("click", function () {
            const values = {
                faculty_id: button.dataset.id,
                name: button.dataset.name,
                email: button.dataset.email,
                department: button.dataset.department,
                phone: button.dataset.phone,
                address: button.dataset.address,
                date_of_birth: button.dataset.dateOfBirth,
                emergency_contact: button.dataset.emergencyContact,
                qualification: button.dataset.qualification,
                designation: button.dataset.designation,
                gender: button.dataset.gender
            };
            Object.entries(values).forEach(function ([key, value]) {
                editProfileForm.elements.namedItem(key).value = value || "";
            });
            editProfileForm.elements.namedItem("password").required = !button.dataset.email;
            profileDialog.showModal();
        });
    });

    document.getElementById("closeEditProfile")?.addEventListener("click", function () {
        profileDialog?.close();
    });

    editProfileForm?.addEventListener("submit", function (event) {
        event.preventDefault();
        const feedback = document.getElementById("editProfileFeedback");
        const submit = editProfileForm.querySelector("button[type=submit]");
        const data = Object.fromEntries(new FormData(editProfileForm));
        const facultyId = data.faculty_id;
        delete data.faculty_id;
        submit.disabled = true;
        fetch(`/api/admin/faculty/${encodeURIComponent(facultyId)}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data)
        })
            .then(readApiResponse)
            .then(function () {
                showFormMessage(feedback, "Faculty profile saved.", true);
                window.setTimeout(function () { window.location.reload(); }, 600);
            })
            .catch(function (error) { showFormMessage(feedback, error.message); })
            .finally(function () { submit.disabled = false; });
    });

    const leaveForm = document.getElementById("leaveRequestForm");
    leaveForm?.addEventListener("submit", function (event) {
        event.preventDefault();
        const feedback = document.getElementById("leaveFormFeedback");
        const submit = leaveForm.querySelector("button[type=submit]");
        submit.disabled = true;
        fetch("/api/faculty/leave", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(Object.fromEntries(new FormData(leaveForm)))
        })
            .then(readApiResponse)
            .then(function (result) {
                const tbody = document.getElementById("facultyLeaveRows");
                tbody?.querySelector(".empty-state")?.closest("tr")?.remove();
                if (tbody) {
                    const row = document.createElement("tr");
                    row.innerHTML = `<td>${escapeHtml(result.leave.start_date)} – ${escapeHtml(result.leave.end_date)}</td><td>${escapeHtml(result.leave.reason)}</td><td><span class="status leave">Pending</span></td>`;
                    tbody.prepend(row);
                }
                leaveForm.reset();
                showFormMessage(feedback, result.message, true);
            })
            .catch(function (error) { showFormMessage(feedback, error.message); })
            .finally(function () { submit.disabled = false; });
    });

    document.getElementById("hodLeaveRows")?.addEventListener("click", function (event) {
        const button = event.target.closest(".review-leave");
        if (!button) return;
        const feedback = document.getElementById("leaveReviewFeedback");
        button.disabled = true;
        fetch(`/api/hod/leave-requests/${encodeURIComponent(button.dataset.id)}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: button.dataset.status })
        })
            .then(readApiResponse)
            .then(function (result) {
                const row = button.closest("tr");
                row.querySelector("td:nth-child(4)").innerHTML =
                    `<span class="status ${result.status === "Approved" ? "present" : "absent"}">${escapeHtml(result.status)}</span>`;
                row.querySelector("td:last-child").textContent = "Reviewed";
                showFormMessage(feedback, `Leave request ${result.status.toLowerCase()}.`, true);
            })
            .catch(function (error) {
                button.disabled = false;
                showFormMessage(feedback, error.message);
            });
    });

});

function readApiResponse(response) {
    return response.json().then(function (result) {
        if (!response.ok) throw new Error(result.error || "The request could not be completed");
        return result;
    });
}

function bindAccountForm(formId, endpoint, feedbackId) {
    const form = document.getElementById(formId);
    if (!form) return;
    const feedback = document.getElementById(feedbackId);
    form.addEventListener("submit", function (event) {
        event.preventDefault();
        const submit = form.querySelector("button[type=submit]");
        submit.disabled = true;
        fetch(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(Object.fromEntries(new FormData(form)))
        })
            .then(readApiResponse)
            .then(function (result) {
                const email = result.credentials?.email || result.account?.email;
                showFormMessage(feedback, `Account created for ${email}. Share the email and password you entered with the staff member.`, true);
                form.reset();
                window.setTimeout(function () { window.location.reload(); }, 1200);
            })
            .catch(function (error) { showFormMessage(feedback, error.message); })
            .finally(function () { submit.disabled = false; });
    });
}

function showFormMessage(element, message, success) {
    if (!element) {
        element = document.createElement("p");
        element.className = "form-feedback attendance-feedback";
        element.setAttribute("role", "status");
        document.querySelector(".attendance-action-card")?.appendChild(element);
    }
    if (!element) return;
    element.textContent = message;
    element.classList.toggle("success", Boolean(success));
    element.classList.toggle("error", !success);
}

function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (character) {
        return {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        }[character];
    });
}
