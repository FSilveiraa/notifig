// Shared helpers for every page.

// An error response from the API. `message` is the server's plain-text body.
class ApiError extends Error {
    constructor(status, message) {
        super(message || `Error ${status}`);
        this.status = status;
    }
}


// Calls the API with an optional JSON body, and returns the parsed JSON response
// (or null when the response has no body). Throws ApiError on an error status.
//
// Any request without a valid session is redirected to /login by the server, and
// fetch follows that redirect silently. That case is turned into a real page
// navigation, so an expired session lands the user on the login page.
async function api(method, url, body) {
    const options = { method, headers: {} };
    if (body !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }

    const response = await fetch(url, options);

    if (response.redirected && new URL(response.url).pathname === "/login") {
        window.location.href = "/login";
        // Never resolves: the page is navigating away
        return new Promise(() => {});
    }
    if (!response.ok) {
        throw new ApiError(response.status, await response.text());
    }

    const text = await response.text();
    return text ? JSON.parse(text) : null;
}


// Shows `message` in the page's #error-banner. An empty message hides the banner.
function showError(message) {
    const banner = document.getElementById("error-banner");
    if (!banner) return;
    banner.textContent = message || "";
    banner.style.display = message ? "block" : "none";
}


// Runs an async action, showing any error it throws in the banner instead of
// letting it vanish into the console.
async function withErrors(action) {
    showError(null);
    try {
        return await action();
    } catch (error) {
        showError(error.message);
        return undefined;
    }
}


function formatBytes(bytes) {
    if (bytes === 0) return "0 B";
    const units = ["B", "KiB", "MiB", "GiB", "TiB"];
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    const value = bytes / Math.pow(1024, i);
    return `${i === 0 ? value : value.toFixed(1)} ${units[i]}`;
}


// Marks the sidebar link for the current page, and wires the logout button.
function initSidebar() {
    for (const link of document.querySelectorAll(".sidebar-nav a")) {
        if (link.getAttribute("href") === window.location.pathname) {
            link.setAttribute("aria-current", "page");
        }
    }

    const logout = document.getElementById("logout-button");
    if (logout) {
        logout.addEventListener("click", async () => {
            await withErrors(async () => {
                await api("POST", "/logout");
                window.location.href = "/login";
            });
        });
    }
}


document.addEventListener("DOMContentLoaded", initSidebar);
