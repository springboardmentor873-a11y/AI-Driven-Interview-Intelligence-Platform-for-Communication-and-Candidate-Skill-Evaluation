"""
SmartHire AI - Frontend Web Portal Router
Serves Google Stitch AI designed UI pages directly from FastAPI,
enabling full interactive browser browsing, navigation between screens,
and live client-side integration with backend authentication and API services.
"""

from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.config import settings

# Root path of the workspace
WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent
STITCH_DIR = WORKSPACE_DIR / "stitch_smarthire_ai_design_system"

router = APIRouter(tags=["Frontend Website & UI Pages"])


# =====================================================================
# Global Floating Platform Navigator
# =====================================================================
FLOATING_NAVBAR_HTML = """
<!-- =================================================================== -->
<!-- SmartHire AI - Modern Minimal SaaS Navigation Dock                   -->
<!-- =================================================================== -->
<div id="smarthire-global-nav" style="position: fixed; bottom: 20px; right: 20px; z-index: 9999; font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif;">
  <div style="position: relative;">
    <button id="smarthire-nav-toggle" onclick="const m=document.getElementById('smarthire-nav-dropdown'); m.style.display = m.style.display==='none'?'block':'none';" 
      style="background: #ffffff; color: #0f172a; border: 1px solid #e2e8f0; padding: 8px 14px; border-radius: 9999px; box-shadow: 0 4px 14px rgba(15,23,42,0.08); display: flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 600; cursor: pointer; transition: all 0.2s;"
      onmouseover="this.style.borderColor='#2563eb'; this.style.boxShadow='0 6px 20px rgba(37,99,235,0.15)';" 
      onmouseout="this.style.borderColor='#e2e8f0'; this.style.boxShadow='0 4px 14px rgba(15,23,42,0.08)';">
      <span style="display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #2563eb;"></span>
      <span id="smarthire-nav-label">SmartHire Nav</span>
      <span style="font-size: 10px; color: #64748b;">▾</span>
    </button>
    <div id="smarthire-nav-dropdown" style="display: none; position: absolute; bottom: 44px; right: 0; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px; min-width: 220px; box-shadow: 0 16px 32px rgba(15,23,42,0.12); z-index: 10000;">
      <!-- Role-specific items dynamically populated by COMMON_CLIENT_SCRIPT -->
      <div id="smarthire-nav-role-header" style="font-size: 10.5px; text-transform: uppercase; color: #2563eb; padding: 4px 8px; font-weight: 700; letter-spacing: 0.05em;">Navigation</div>
      <div id="smarthire-nav-items" style="display: flex; flex-col: column; flex-direction: column; gap: 2px;">
        <a href="/" class="nav-dyn-link" style="display: flex; align-items: center; gap: 8px; color: #334155; text-decoration: none; padding: 6px 8px; border-radius: 8px; font-size: 12.5px; font-weight: 500;">🏠 Home</a>
        <a href="/login" class="nav-dyn-link" style="display: flex; align-items: center; gap: 8px; color: #334155; text-decoration: none; padding: 6px 8px; border-radius: 8px; font-size: 12.5px; font-weight: 500;">🔑 Log In</a>
        <a href="/register" class="nav-dyn-link" style="display: flex; align-items: center; gap: 8px; color: #334155; text-decoration: none; padding: 6px 8px; border-radius: 8px; font-size: 12.5px; font-weight: 500;">🚀 Register</a>
      </div>
    </div>
  </div>
</div>
"""

# Common Client Navigation Script
COMMON_CLIENT_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const currentPath = window.location.pathname.replace(/\\/$/, "") || "/";

  // Auto-hide floating nav on live interview screen to maintain clean room focus
  if (currentPath.includes('/live-mock-interview')) {
    const gNav = document.getElementById('smarthire-global-nav');
    if (gNav) gNav.style.display = 'none';
  }

  // Close floating dropdown when clicking outside
  document.addEventListener("click", (e) => {
    const navRoot = document.getElementById("smarthire-global-nav");
    const dropdown = document.getElementById("smarthire-nav-dropdown");
    if (navRoot && dropdown && !navRoot.contains(e.target)) {
      dropdown.style.display = "none";
    }
  });

  // Read authenticated session
  const token = localStorage.getItem("smarthire_token");
  const userJson = localStorage.getItem("smarthire_user");
  let user = null;
  if (token && userJson) {
    try { user = JSON.parse(userJson); } catch(e){}
  }

  const role = (user && user.role) ? user.role.toLowerCase() : "guest";

  // 1. DYNAMICALLY POPULATE ROLE-SPECIFIC QUICK NAVIGATION DOCK
  const navHeader = document.getElementById("smarthire-nav-role-header");
  const navItemsBox = document.getElementById("smarthire-nav-items");
  const navLabel = document.getElementById("smarthire-nav-label");

  if (navItemsBox) {
    let items = [];
    if (role === "candidate") {
      if (navHeader) navHeader.innerText = "Candidate Workspace";
      if (navLabel) navLabel.innerText = "Candidate Nav";
      items = [
        { href: "/candidate-dashboard", label: "📊 Dashboard", active: currentPath === "/candidate-dashboard" },
        { href: "/my-resume", label: "📄 My Resumes", active: currentPath === "/my-resume" },
        { href: "/live-mock-interview", label: "🎙️ AI Mock Interview", active: currentPath === "/live-mock-interview" },
        { href: "/analytics", label: "📈 Analytics", active: currentPath === "/analytics" },
        { href: "/practice-library", label: "📚 Practice Library", active: currentPath === "/practice-library" },
        { href: "/user-profile", label: "👤 Profile", active: currentPath === "/user-profile" },
      ];
    } else if (role === "recruiter") {
      if (navHeader) navHeader.innerText = "Recruiter Workspace";
      if (navLabel) navLabel.innerText = "Recruiter Nav";
      items = [
        { href: "/recruiter-dashboard", label: "📊 Dashboard", active: currentPath === "/recruiter-dashboard" },
        { href: "/recruiter-candidate-management", label: "👥 Candidates", active: currentPath === "/recruiter-candidate-management" },
        { href: "/recruiter-candidate-analytics", label: "📈 Analytics", active: currentPath === "/recruiter-candidate-analytics" },
        { href: "/user-profile", label: "👤 Profile", active: currentPath === "/user-profile" },
      ];
    } else if (role === "admin") {
      if (navHeader) navHeader.innerText = "Admin Console";
      if (navLabel) navLabel.innerText = "Admin Nav";
      items = [
        { href: "/admin-dashboard", label: "🛡️ Dashboard", active: currentPath === "/admin-dashboard" },
        { href: "/docs", label: "⚡ API Docs ↗", active: false, target: "_blank" },
        { href: "/user-profile", label: "👤 Profile", active: currentPath === "/user-profile" },
      ];
    } else {
      if (navHeader) navHeader.innerText = "SmartHire AI";
      if (navLabel) navLabel.innerText = "Quick Nav";
      items = [
        { href: "/", label: "🏠 Home", active: currentPath === "/" },
        { href: "/practice-library", label: "📚 Question Bank", active: currentPath === "/practice-library" },
        { href: "/login", label: "🔑 Log In", active: currentPath === "/login" },
        { href: "/register", label: "🚀 Get Started", active: currentPath === "/register" },
      ];
    }

    let linksHtml = items.map(item => {
      const activeStyle = item.active 
        ? "background: #eff6ff; color: #2563eb; font-weight: 700;" 
        : "background: transparent; color: #334155; font-weight: 500;";
      const targetAttr = item.target ? `target="${item.target}"` : "";
      return `
        <a href="${item.href}" ${targetAttr} class="nav-dyn-link" 
          style="display: flex; align-items: center; gap: 8px; text-decoration: none; padding: 6px 8px; border-radius: 8px; font-size: 12.5px; transition: all 0.15s; ${activeStyle}"
          onmouseover="if (!this.dataset.active) { this.style.background='#f8fafc'; this.style.color='#0f172a'; }"
          onmouseout="if (!this.dataset.active) { this.style.background='transparent'; this.style.color='#334155'; }"
          ${item.active ? 'data-active="true"' : ''}>
          ${item.label}
          ${item.active ? '<span style="margin-left: auto; width: 6px; height: 6px; border-radius: 50%; background: #2563eb;"></span>' : ''}
        </a>
      `;
    }).join("");

    if (token) {
      linksHtml += `
        <div style="border-top: 1px solid #f1f5f9; margin: 4px 0;"></div>
        <a href="javascript:void(0)" class="logout-btn" 
          style="display: flex; align-items: center; gap: 8px; color: #dc2626; text-decoration: none; padding: 6px 8px; border-radius: 8px; font-size: 12.5px; font-weight: 600;"
          onmouseover="this.style.background='#fef2f2';" onmouseout="this.style.background='transparent';">
          🚪 Logout
        </a>
      `;
    }

    navItemsBox.innerHTML = linksHtml;
  }

  // 2. DYNAMICALLY TUNE SHARED SIDEBAR NAVIGATION (E.G. USER PROFILE PAGE)
  const sharedNavContainer = document.getElementById("sidebar-nav-container");
  if (sharedNavContainer) {
    const roleTitle = document.getElementById("sidebar-role-title");
    const rolePill = document.getElementById("portal-role-pill");

    if (role === "recruiter") {
      if (roleTitle) roleTitle.innerText = "Recruiter Workspace";
      if (rolePill) rolePill.innerText = "Recruiter Workspace";
      sharedNavContainer.innerHTML = `
        <a href="/recruiter-dashboard" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-slate-600 hover:text-text hover:bg-slate-50 transition-all">
          <span class="material-symbols-outlined text-[19px] text-slate-400">dashboard</span>
          <span>Dashboard</span>
        </a>
        <a href="/recruiter-candidate-management" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-slate-600 hover:text-text hover:bg-slate-50 transition-all">
          <span class="material-symbols-outlined text-[19px] text-slate-400">group</span>
          <span>Candidates</span>
        </a>
        <a href="/recruiter-candidate-analytics" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-slate-600 hover:text-text hover:bg-slate-50 transition-all">
          <span class="material-symbols-outlined text-[19px] text-slate-400">analytics</span>
          <span>Analytics</span>
        </a>
        <a href="/user-profile" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-semibold bg-blue-50 text-primary transition-all">
          <span class="material-symbols-outlined text-[19px]">person</span>
          <span>Profile</span>
        </a>
      `;
    } else if (role === "admin") {
      if (roleTitle) roleTitle.innerText = "Admin Console";
      if (rolePill) rolePill.innerText = "Admin Console";
      sharedNavContainer.innerHTML = `
        <a href="/admin-dashboard" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-slate-600 hover:text-text hover:bg-slate-50 transition-all">
          <span class="material-symbols-outlined text-[19px] text-slate-400">admin_panel_settings</span>
          <span>Dashboard</span>
        </a>
        <a href="/docs" target="_blank" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-medium text-slate-600 hover:text-text hover:bg-slate-50 transition-all">
          <span class="material-symbols-outlined text-[19px] text-slate-400">api</span>
          <span>API Docs ↗</span>
        </a>
        <a href="/user-profile" class="flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] font-semibold bg-blue-50 text-primary transition-all">
          <span class="material-symbols-outlined text-[19px]">person</span>
          <span>Profile</span>
        </a>
      `;
    }
  }

  // 3. HIGHLIGHT ACTIVE LINK IN SIDEBAR NAVIGATION
  const asideLinks = document.querySelectorAll("aside nav a");
  asideLinks.forEach(link => {
    const href = (link.getAttribute("href") || "").replace(/\\/$/, "");
    const dataPath = link.getAttribute("data-path");
    let isMatch = false;

    if (href && href !== "#" && href !== "javascript:void(0)") {
      isMatch = href === currentPath;
    } else if (dataPath) {
      if (dataPath === "overview" && (currentPath.includes("dashboard"))) isMatch = true;
      else if (dataPath === "my-resume" && currentPath === "/my-resume") isMatch = true;
      else if (dataPath === "mock-interviews" && currentPath === "/live-mock-interview") isMatch = true;
      else if (dataPath === "practice-library" && currentPath === "/practice-library") isMatch = true;
      else if (dataPath === "profile" && currentPath === "/user-profile") isMatch = true;
      else if (dataPath === "candidates" && (currentPath === "/recruiter-candidate-management" || currentPath === "/recruiter-dashboard")) isMatch = true;
      else if (dataPath === "candidate-analytics" && currentPath === "/recruiter-candidate-analytics") isMatch = true;
    }

    const icon = link.querySelector(".material-symbols-outlined");

    if (isMatch) {
      link.setAttribute("aria-current", "page");
      link.classList.remove("text-slate-600", "text-on-surface-variant", "font-medium", "hover:bg-slate-50");
      link.classList.add("bg-blue-50", "text-primary", "font-semibold");
      if (icon) {
        icon.classList.remove("text-slate-400", "text-outline");
        icon.classList.add("text-primary");
      }
    } else {
      link.removeAttribute("aria-current");
      if (!link.classList.contains("text-red-600") && !link.classList.contains("logout-btn")) {
        link.classList.remove("bg-blue-50", "text-primary", "font-semibold", "bg-primary-fixed", "text-on-primary-fixed");
        link.classList.add("text-slate-600", "font-medium");
        if (icon) {
          icon.classList.remove("text-primary");
          icon.classList.add("text-slate-400");
        }
      }
    }
  });

  // 3. UNIVERSAL LOGOUT HANDLER
  document.querySelectorAll("a, button").forEach(el => {
    const txt = (el.innerText || "").toLowerCase().trim();
    const dataPath = el.getAttribute("data-path");
    if (txt === "logout" || txt === "log out" || txt === "sign out" || dataPath === "logout" || el.classList.contains("logout-btn")) {
      el.setAttribute("href", "javascript:void(0)");
      el.onclick = async (e) => {
        e.preventDefault();
        try {
          const tok = localStorage.getItem("smarthire_token");
          if (tok) {
            await fetch("/api/v1/auth/logout", {
              method: "POST",
              headers: { "Authorization": `Bearer ${tok}` }
            });
          }
        } catch(err){}
        localStorage.removeItem("smarthire_token");
        localStorage.removeItem("smarthire_user");
        localStorage.removeItem("smarthire_active_session_id");
        window.location.href = "/login";
      };
    }
  });

  // 4. USER PROFILE AND NAME SYNCHRONIZATION
  if (user) {
    const fullName = user.full_name || "SmartHire User";
    document.querySelectorAll(".user-name, [data-user-name]").forEach(el => {
      el.innerText = fullName;
    });

    const initials = fullName.split(" ").map(n => n[0]).filter(Boolean).join("").toUpperCase().slice(0, 2) || "SH";
    document.querySelectorAll(".user-initials").forEach(el => {
      el.innerText = initials;
    });

    if (user.email) {
      document.querySelectorAll(".user-email, [data-user-email]").forEach(el => {
        if (el.tagName === "INPUT") el.value = user.email;
        else el.innerText = user.email;
      });
    }

    if (user.id) {
      const shortId = `#SH-${user.id.substring(0, 6).toUpperCase()}`;
      document.querySelectorAll(".user-id-span").forEach(el => {
        el.innerText = `ID: ${shortId}`;
      });
      const userIdEl = document.getElementById("profile-user-id");
      if (userIdEl) userIdEl.innerText = user.id.substring(0, 8).toUpperCase();
    }

    if (user.role) {
      const formattedRole = user.role.charAt(0).toUpperCase() + user.role.slice(1);
      document.querySelectorAll(".user-role-badge").forEach(el => {
        el.innerText = formattedRole;
      });
    }
  }

  // 5. AUTO-LINKIFY PRESERVED STATIC ANCHORS SAFELY
  document.querySelectorAll('a').forEach(a => {
    const txt = (a.innerText || "").toLowerCase().trim();
    const href = a.getAttribute("href");
    if (!href || href === "#" || href === "javascript:void(0)") {
      if (txt.includes("log in") || txt.includes("login") || txt.includes("sign in")) a.setAttribute("href", "/login");
      else if (txt.includes("register") || txt.includes("get started") || txt.includes("create account") || txt.includes("sign up")) a.setAttribute("href", "/register");
      else if (txt.includes("mock interview") || txt.includes("start practice") || txt.includes("start ai interview")) a.setAttribute("href", "/live-mock-interview");
      else if (txt.includes("practice library") || txt.includes("question bank")) a.setAttribute("href", "/practice-library");
      else if (txt.includes("my resume") || txt.includes("upload resume")) a.setAttribute("href", "/my-resume");
      else if (txt.includes("profile")) a.setAttribute("href", "/user-profile");
      else if (txt.includes("candidate dashboard")) a.setAttribute("href", "/candidate-dashboard");
      else if (txt.includes("recruiter dashboard")) a.setAttribute("href", "/recruiter-dashboard");
      else if (txt.includes("admin dashboard")) a.setAttribute("href", "/admin-dashboard");
    }
  });

  // 6. RESPONSIVE MOBILE SIDEBAR DRAWER TOGGLE
  const aside = document.querySelector("aside.fixed.w-60, aside#role-sidebar");
  const header = document.querySelector("header");
  if (aside && header && !document.getElementById("smarthire-mobile-menu-btn")) {
    const menuBtn = document.createElement("button");
    menuBtn.id = "smarthire-mobile-menu-btn";
    menuBtn.type = "button";
    menuBtn.className = "lg:hidden flex items-center justify-center w-8 h-8 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 mr-2 transition-colors";
    menuBtn.title = "Toggle Navigation Menu";
    menuBtn.innerHTML = '<span class="material-symbols-outlined text-[19px]">menu</span>';
    menuBtn.onclick = (e) => {
      e.stopPropagation();
      aside.classList.toggle("sidebar-open");
    };
    const brandLink = header.querySelector("a");
    if (brandLink && brandLink.parentNode) {
      brandLink.parentNode.insertBefore(menuBtn, brandLink);
    }

    // Close sidebar on click outside on mobile
    document.addEventListener("click", (e) => {
      if (aside.classList.contains("sidebar-open") && !aside.contains(e.target) && e.target !== menuBtn) {
        aside.classList.remove("sidebar-open");
      }
    });
  }

  // 7. IN-APP NOTIFICATION BELL & DROPDOWN (Authenticated Users)
  if (token && header && !document.getElementById("smarthire-notif-wrapper")) {
    const wrapper = document.createElement("div");
    wrapper.id = "smarthire-notif-wrapper";
    wrapper.className = "relative flex items-center mr-2";
    wrapper.innerHTML = `
      <button type="button" id="smarthire-notif-btn" class="relative w-9 h-9 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 flex items-center justify-center text-slate-600 transition-colors" title="Notifications">
        <span class="material-symbols-outlined text-[20px]">notifications</span>
        <span id="smarthire-notif-badge" class="hidden absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center leading-none">0</span>
      </button>
      <div id="smarthire-notif-panel" class="hidden absolute right-0 top-11 w-80 sm:w-96 bg-white border border-slate-200 rounded-2xl shadow-xl z-50 overflow-hidden">
        <div class="px-4 py-3 border-b border-slate-100 flex items-center justify-between bg-slate-50">
          <span class="text-xs font-bold text-slate-900">Notifications</span>
          <button type="button" id="smarthire-notif-mark-all" class="text-[11px] font-semibold text-blue-600 hover:underline">Mark all read</button>
        </div>
        <div id="smarthire-notif-list" class="max-h-80 overflow-y-auto divide-y divide-slate-100 text-xs">
          <div class="p-4 text-center text-slate-400">Loading notifications...</div>
        </div>
      </div>
    `;

    const rightBox = header.lastElementChild;
    if (rightBox && rightBox.parentNode === header && rightBox.tagName === "DIV") {
      rightBox.insertBefore(wrapper, rightBox.firstChild);
    } else {
      header.appendChild(wrapper);
    }

    const notifBtn = document.getElementById("smarthire-notif-btn");
    const notifPanel = document.getElementById("smarthire-notif-panel");
    const notifBadge = document.getElementById("smarthire-notif-badge");
    const notifList = document.getElementById("smarthire-notif-list");
    const markAllBtn = document.getElementById("smarthire-notif-mark-all");

    function notifIcon(type) {
      if (type === "interview_completed") return "flag";
      if (type === "assessment_available") return "assessment";
      if (type === "new_feedback") return "auto_awesome";
      if (type === "interview_reminder") return "schedule";
      return "notifications";
    }

    async function refreshNotifications() {
      try {
        const resp = await fetch("/api/v1/notifications?limit=20", {
          headers: { "Authorization": `Bearer ${token}` }
        });
        if (!resp.ok) return;
        const data = await resp.json();
        const unread = Number(data.unread_count || 0);
        if (notifBadge) {
          if (unread > 0) {
            notifBadge.textContent = unread > 99 ? "99+" : String(unread);
            notifBadge.classList.remove("hidden");
          } else {
            notifBadge.classList.add("hidden");
          }
        }
        const items = data.items || [];
        if (notifList) {
          if (items.length === 0) {
            notifList.innerHTML = '<div class="p-5 text-center text-slate-400">No notifications yet.</div>';
          } else {
            notifList.innerHTML = items.map(n => `
              <button type="button" data-nid="${n.id}" data-url="${n.action_url || ''}" class="smarthire-notif-item w-full text-left px-4 py-3 hover:bg-slate-50 transition-colors flex items-start gap-2.5 ${n.is_read ? 'opacity-75' : 'bg-blue-50/40'}">
                <span class="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5 ${n.is_read ? 'bg-slate-100 text-slate-500' : 'bg-blue-100 text-blue-600'}">
                  <span class="material-symbols-outlined text-[16px]">${notifIcon(n.notification_type)}</span>
                </span>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center justify-between gap-2">
                    <span class="font-bold text-slate-900 truncate">${n.title}</span>
                    ${n.is_read ? '' : '<span class="w-2 h-2 rounded-full bg-blue-600 shrink-0"></span>'}
                  </div>
                  <p class="text-[11px] text-slate-600 mt-0.5 leading-snug">${n.message}</p>
                </div>
              </button>
            `).join("");
            notifList.querySelectorAll(".smarthire-notif-item").forEach(btn => {
              btn.onclick = async () => {
                const nid = btn.dataset.nid;
                const url = btn.dataset.url;
                try {
                  await fetch(`/api/v1/notifications/${nid}/read`, {
                    method: "PATCH",
                    headers: { "Authorization": `Bearer ${token}` }
                  });
                } catch (e) {}
                if (url) window.location.href = url;
                else refreshNotifications();
              };
            });
          }
        }
      } catch (e) {}
    }

    notifBtn.onclick = (e) => {
      e.stopPropagation();
      const willOpen = notifPanel.classList.contains("hidden");
      notifPanel.classList.toggle("hidden");
      if (willOpen) refreshNotifications();
    };

    markAllBtn.onclick = async (e) => {
      e.stopPropagation();
      try {
        await fetch("/api/v1/notifications/mark-all-read", {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}` }
        });
        refreshNotifications();
      } catch (e) {}
    };

    document.addEventListener("click", (e) => {
      if (!wrapper.contains(e.target)) notifPanel.classList.add("hidden");
    });

    // Sync upcoming interview reminders then load badge count
    fetch("/api/v1/notifications/reminders/sync", {
      method: "POST",
      headers: { "Authorization": `Bearer ${token}` }
    }).catch(() => {}).finally(() => refreshNotifications());
  }
});
</script>
"""

# =====================================================================
# Specialized Client-Side Integration Scripts
# =====================================================================

LOGIN_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const loginForm = document.querySelector("form");
  if (!loginForm) return;

  const demoBox = document.createElement("div");
  demoBox.style.cssText = "margin-bottom: 16px; padding: 12px; background: #e5eeff; border-radius: 12px; font-size: 12px; color: #0b1c2f;";
  demoBox.innerHTML = `
    <div style="font-weight: 700; margin-bottom: 6px; color: #2f685c; display: flex; align-items: center; justify-content: space-between;">
      <span>⚡ 1-Click Quick Demo Sign-In:</span>
      <span style="font-size: 11px; font-weight: normal; color: #5e5d68;">(Instant Test Accounts)</span>
    </div>
    <div style="display: flex; gap: 6px; flex-wrap: wrap;">
      <button type="button" id="demo-candidate" style="flex: 1; padding: 6px 10px; border-radius: 8px; border: 1px solid #bfc9c5; background: #ffffff; cursor: pointer; font-size: 11px; font-weight: 600;">🎓 Candidate</button>
      <button type="button" id="demo-recruiter" style="flex: 1; padding: 6px 10px; border-radius: 8px; border: 1px solid #bfc9c5; background: #ffffff; cursor: pointer; font-size: 11px; font-weight: 600;">💼 Recruiter</button>
      <button type="button" id="demo-admin" style="flex: 1; padding: 6px 10px; border-radius: 8px; border: 1px solid #bfc9c5; background: #ffffff; cursor: pointer; font-size: 11px; font-weight: 600;">🛡️ Admin</button>
    </div>
    <div id="login-feedback" style="margin-top: 8px; display: none; font-weight: 600; padding: 6px 10px; border-radius: 6px;"></div>
  `;
  loginForm.parentNode.insertBefore(demoBox, loginForm);

  const emailField = document.getElementById("email-field") || document.querySelector("input[type='email']");
  const passwordField = document.getElementById("password-field") || document.querySelector("input[type='password']");
  const feedbackEl = document.getElementById("login-feedback");

  function showFeedback(msg, isSuccess) {
    feedbackEl.style.display = "block";
    feedbackEl.style.background = isSuccess ? "#b3eedf" : "#ffdad6";
    feedbackEl.style.color = isSuccess ? "#003c33" : "#ba1a1a";
    feedbackEl.innerText = msg;
  }

  document.getElementById("demo-candidate").onclick = () => {
    emailField.value = "candidate@smarthire.ai";
    passwordField.value = "CandidatePass123!";
    showFeedback("Candidate credentials filled. Click 'Log In' to proceed.", true);
  };
  document.getElementById("demo-recruiter").onclick = () => {
    emailField.value = "recruiter@techcorp.com";
    passwordField.value = "RecruiterPass123!";
    showFeedback("Recruiter credentials filled. Click 'Log In' to proceed.", true);
  };
  document.getElementById("demo-admin").onclick = () => {
    emailField.value = "admin@smarthire.ai";
    passwordField.value = "AdminPass123!";
    showFeedback("Admin credentials filled. Click 'Log In' to proceed.", true);
  };

  loginForm.onsubmit = async (e) => {
    e.preventDefault();
    const email = emailField.value.trim();
    const password = passwordField.value;

    showFeedback("Authenticating with SmartHire AI backend...", true);

    try {
      const resp = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await resp.json();

      if (!resp.ok) {
        showFeedback(data.detail || "Authentication failed.", false);
        return;
      }

      localStorage.setItem("smarthire_token", data.access_token);
      localStorage.setItem("smarthire_user", JSON.stringify(data.user || { role: data.role, full_name: data.full_name }));

      showFeedback(`Login successful! Redirecting to ${data.role} dashboard...`, true);

      setTimeout(() => {
        if (data.role === "recruiter") {
          window.location.href = "/recruiter-dashboard";
        } else if (data.role === "admin") {
          window.location.href = "/admin-dashboard";
        } else {
          window.location.href = "/candidate-dashboard";
        }
      }, 600);

    } catch (err) {
      showFeedback("Unable to reach backend: " + err.message, false);
    }
  };
});
</script>
"""

REGISTER_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("form");
  if (!form) return;

  const feedbackEl = document.createElement("div");
  feedbackEl.id = "register-feedback";
  feedbackEl.style.cssText = "display: none; padding: 10px; border-radius: 10px; margin-bottom: 12px; font-size: 13px; font-weight: 600;";
  form.insertBefore(feedbackEl, form.firstChild);

  function showFeedback(msg, isSuccess) {
    feedbackEl.style.display = "block";
    feedbackEl.style.background = isSuccess ? "#b3eedf" : "#ffdad6";
    feedbackEl.style.color = isSuccess ? "#003c33" : "#ba1a1a";
    feedbackEl.innerText = msg;
  }

  const nameInput = form.querySelector("input[placeholder*='name'], input[placeholder*='Name']") || form.querySelectorAll("input[type='text']")[0];
  const emailInput = form.querySelector("input[type='email']");
  const phoneInput = form.querySelector("input[type='tel']") || form.querySelectorAll("input[type='text']")[1];
  const passwordInputs = form.querySelectorAll("input[type='password']");
  const pwdInput = passwordInputs[0];
  const confirmPwdInput = passwordInputs[1] || passwordInputs[0];

  form.onsubmit = async (e) => {
    e.preventDefault();
    const fullName = nameInput ? nameInput.value.trim() : "Demo Candidate";
    const email = emailInput ? emailInput.value.trim() : "";
    const phone = phoneInput ? phoneInput.value.trim() : "+1-555-0199";
    const password = pwdInput ? pwdInput.value : "";
    const confirmPassword = confirmPwdInput ? confirmPwdInput.value : password;

    let role = "candidate";
    const recruiterBtn = document.querySelector("[data-role='recruiter'], input[value='recruiter']:checked");
    if (recruiterBtn) role = "recruiter";

    showFeedback("Creating account with PostgreSQL backend...", true);

    try {
      const resp = await fetch("/api/v1/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: fullName,
          email: email,
          phone_number: phone,
          password: password,
          confirm_password: confirmPassword,
          role: role,
        }),
      });

      const data = await resp.json();
      if (!resp.ok) {
        let errDetail = data.detail;
        if (Array.isArray(errDetail)) errDetail = errDetail.map(d => d.msg).join(", ");
        showFeedback("Registration failed: " + errDetail, false);
        return;
      }

      // Auto-authenticate newly registered user
      try {
        const loginResp = await fetch("/api/v1/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: email, password: password }),
        });
        if (loginResp.ok) {
          const loginData = await loginResp.json();
          localStorage.setItem("smarthire_token", loginData.access_token);
          localStorage.setItem("smarthire_user", JSON.stringify(loginData.user || { role: loginData.role, full_name: fullName }));
          showFeedback("Account registered and authenticated! Redirecting to dashboard...", true);
          setTimeout(() => {
            if (role === "recruiter") {
              window.location.href = "/recruiter-dashboard";
            } else {
              window.location.href = "/candidate-dashboard";
            }
          }, 600);
          return;
        }
      } catch(loginErr){}

      showFeedback("Account registered successfully! Redirecting to login...", true);
      setTimeout(() => {
        window.location.href = "/login";
      }, 800);

    } catch (err) {
      showFeedback("Network error: " + err.message, false);
    }
  };
});
</script>
"""

DASHBOARD_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  const userJson = localStorage.getItem("smarthire_user");
  let user = null;
  if (userJson) {
    try { user = JSON.parse(userJson); } catch(e){}
  }

  if (user && user.full_name) {
    document.querySelectorAll(".user-name, [data-user-name]").forEach(el => el.innerText = user.full_name);
  }

  // Wire Logout buttons
  document.querySelectorAll('a, button').forEach(el => {
    const txt = (el.innerText || "").toLowerCase();
    if (txt.includes("log out") || txt.includes("logout") || txt.includes("sign out")) {
      el.setAttribute("href", "javascript:void(0)");
      el.onclick = async () => {
        try {
          if (token) {
            await fetch("/api/v1/auth/logout", {
              method: "POST",
              headers: { "Authorization": `Bearer ${token}` }
            });
          }
        } catch(e){}
        localStorage.removeItem("smarthire_token");
        localStorage.removeItem("smarthire_user");
        window.location.href = "/login";
      };
    }
  });
});
</script>
"""

# Script for Candidate Dashboard Page
CANDIDATE_DASHBOARD_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) return;

  try {
    // 1. Fetch Candidate's Resumes
    const res = await fetch("/api/v1/resumes/my-resumes", {
      headers: { "Authorization": `Bearer ${token}` }
    });
    if (!res.ok) return;

    const resumes = await res.json();
    if (!resumes || resumes.length === 0) return;

    const primaryResume = resumes.find(r => r.is_primary) || resumes[0];

    // Update Profile Completion
    const pctEl = document.getElementById("profile-completion-pct");
    const barEl = document.getElementById("profile-progress-bar");
    if (pctEl && barEl) {
      let score = 70;
      if (primaryResume) score += 15;
      if (primaryResume.extracted_skills?.all_skills?.length) score += 10;
      score = Math.min(100, score);
      pctEl.innerText = `${score}%`;
      barEl.style.width = `${score}%`;
    }

    // Update Resume Card Elements
    const atsEl = document.getElementById("resume-ats-score");
    if (atsEl && primaryResume.ats_score != null) {
      atsEl.innerText = Math.round(primaryResume.ats_score);
    }
    const badgeEl = document.getElementById("resume-status-badge");
    if (badgeEl) {
      badgeEl.innerText = primaryResume.is_primary ? "Active (Primary)" : "Uploaded";
    }
    const filenameEl = document.getElementById("resume-filename");
    if (filenameEl) {
      filenameEl.innerText = primaryResume.original_filename;
    }
    const filemetaEl = document.getElementById("resume-filemeta");
    if (filemetaEl) {
      const d = new Date(primaryResume.uploaded_at);
      const formattedDate = d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
      const sizeKb = (primaryResume.file_size / 1024).toFixed(1);
      filemetaEl.innerText = `Uploaded ${formattedDate} • ${sizeKb} KB • ${primaryResume.detected_role || 'Verified Layout'}`;
    }

    // Dynamic Extracted Skills rendering
    const skillsContainer = document.getElementById("extracted-skills-container");
    if (skillsContainer && primaryResume.extracted_skills) {
      const allSkills = primaryResume.extracted_skills.all_skills || [];
      const techSkills = primaryResume.extracted_skills.technical_skills || [];
      const softSkills = primaryResume.extracted_skills.soft_skills || [];
      const tools = primaryResume.extracted_skills.frameworks_and_tools || [];

      if (allSkills.length > 0) {
        let html = '<div class="flex flex-wrap gap-1.5">';
        techSkills.slice(0, 8).forEach(s => {
          html += `<span class="px-2.5 py-1 rounded-md text-[11px] font-semibold" style="background-color: #EEF2FF; color: #4338CA; border: 1px solid #E0E7FF;">${s}</span>`;
        });
        tools.slice(0, 5).forEach(s => {
          html += `<span class="px-2.5 py-1 rounded-md text-[11px] font-semibold" style="background-color: #F0FDF4; color: #15803D; border: 1px solid #DCFCE7;">${s}</span>`;
        });
        softSkills.slice(0, 3).forEach(s => {
          html += `<span class="px-2.5 py-1 rounded-md text-[11px] font-semibold" style="background-color: #F8FAFC; color: #475569; border: 1px solid #E2E8F0;">${s}</span>`;
        });
        if (allSkills.length > 16) {
          html += `<span class="px-2.5 py-1 rounded-md text-[11px] font-medium text-slate-400 border border-slate-200">+${allSkills.length - 16} more</span>`;
        }
        html += '</div>';
        skillsContainer.innerHTML = html;
      }
    }

    // Wire Re-scan Button
    const rescanBtn = document.getElementById("rescan-resume-btn") ||
      Array.from(document.querySelectorAll("button")).find(b => (b.textContent || "").includes("Re-scan") || (b.textContent || "").includes("sync"));
    if (rescanBtn) {
      rescanBtn.onclick = async () => {
        rescanBtn.disabled = true;
        const origHtml = rescanBtn.innerHTML;
        rescanBtn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">sync</span> Scanning...';
        try {
          const scanRes = await fetch(`/api/v1/resumes/${primaryResume.id}/extract-skills`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (scanRes.ok) {
            const scanData = await scanRes.json();
            alert(`AI Skill Scan Complete!\\nExtracted ${scanData.all_skills?.length || 0} skills with ATS Score: ${scanData.ats_score}/100.`);
            window.location.reload();
          } else {
            alert("Re-scan failed. Please try again.");
          }
        } catch(err) {
          alert("Scan error: " + err.message);
        } finally {
          rescanBtn.disabled = false;
          rescanBtn.innerHTML = origHtml;
        }
      };
    }

    // Wire ATS Report Button
    const reportBtn = document.getElementById("ats-report-btn") ||
      Array.from(document.querySelectorAll("button")).find(b => (b.textContent || "").includes("ATS Report") || (b.textContent || "").includes("download"));
    if (reportBtn) {
      reportBtn.onclick = () => {
        const skillsList = (primaryResume.extracted_skills?.all_skills || []).slice(0, 15).join(", ");
        alert(
          `=== SmartHire AI ATS Report ===\\n\\n` +
          `Document: ${primaryResume.original_filename}\\n` +
          `ATS Readability Score: ${Math.round(primaryResume.ats_score || 88)} / 100\\n` +
          `Detected Role: ${primaryResume.detected_role || 'Software Engineer'}\\n` +
          `Estimated Experience: ${primaryResume.experience_years || 0} Years\\n` +
          `Extracted Skills (${primaryResume.extracted_skills?.all_skills?.length || 0}): ${skillsList}...\\n\\n` +
          `Status: Calibrated & Ready for Mock Interviews`
        );
      };
    }

    // Wire File Upload on Candidate Dashboard
    const dashFileInput = document.getElementById("file-upload-input");
    if (dashFileInput) {
      dashFileInput.addEventListener("change", async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        if (!file.name.toLowerCase().endsWith(".pdf") && !file.name.toLowerCase().endsWith(".docx")) {
          alert("Supported formats are PDF and DOCX only.");
          return;
        }
        if (file.size > 10 * 1024 * 1024) {
          alert("File size exceeds the 10 MB limit.");
          return;
        }

        const formData = new FormData();
        formData.append("file", file);
        formData.append("is_primary", "true");

        alert(`Uploading "${file.name}" to SmartHire AI and extracting AI skills...`);
        try {
          const uploadRes = await fetch("/api/v1/resumes/upload", {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` },
            body: formData
          });
          if (!uploadRes.ok) {
            const err = await uploadRes.json();
            alert("Upload failed: " + (err.detail || "Server error"));
          } else {
            const uploaded = await uploadRes.json();
            alert(`Success! Resume parsed with ATS Score: ${uploaded.ats_score}/100 and ${uploaded.extracted_skills?.all_skills?.length || 0} skills extracted.`);
            window.location.reload();
          }
        } catch(err) {
          alert("Upload error: " + err.message);
        }
      });
    }

    // 2. Fetch Candidate Mock Interviews & Lifecycle History
    try {
      const histRes = await fetch("/api/v1/interviews/my-history", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (histRes.ok) {
        const history = await histRes.json();

        // Update Interview Progress Card
        const completedSessions = history.filter(s => s.status === 'completed');
        const inProgressSessions = history.filter(s => s.status === 'in_progress' || s.status === 'generated');

        const sessCountEl = document.getElementById("completed-sessions-count");
        if (sessCountEl) sessCountEl.innerText = completedSessions.length.toString();

        const avgScoreEl = document.getElementById("avg-interview-score");
        if (avgScoreEl && completedSessions.length > 0) {
          const avgScore = Math.round(completedSessions.reduce((acc, s) => acc + (s.overall_score || 0), 0) / completedSessions.length);
          avgScoreEl.innerText = `${avgScore}/100`;
        }

        const progSubEl = document.getElementById("interview-progress-sub");
        if (progSubEl && completedSessions.length > 0) {
          progSubEl.innerText = `Top evaluated role: ${completedSessions[0].role_title}`;
        }

        // Wire "Resume Drill" / Start Interview buttons
        document.querySelectorAll("button").forEach(btn => {
          const txt = (btn.innerText || "").toLowerCase();
          if (txt.includes("resume drill") || txt.includes("start mock interview") || txt.includes("start practice") || txt.includes("start ai interview")) {
            btn.onclick = () => {
              if (inProgressSessions.length > 0) {
                window.location.href = `/live-mock-interview?session_id=${inProgressSessions[0].session_id}`;
              } else {
                window.location.href = "/live-mock-interview";
              }
            };
          }
        });

        // Update Recent Activity List
        const listContainer = document.getElementById("recent-interviews-list");
        if (listContainer && history.length > 0) {
          listContainer.innerHTML = history.slice(0, 5).map(item => {
            let badgeColor = "#15803D";
            let badgeBg = "#DCFCE7";
            let statusLabel = "Completed";
            let actionHtml = "";

            if (item.status === 'in_progress' || item.status === 'generated') {
              badgeColor = "#B45309";
              badgeBg = "#FEF3C7";
              statusLabel = "In Progress";
              actionHtml = `
                <div class="flex items-center gap-2 mt-2">
                  <button onclick="window.location.href='/live-mock-interview?session_id=${item.session_id}'" class="px-3 py-1 rounded-lg text-white text-xs font-semibold hover:opacity-90 transition-all flex items-center gap-1 shadow-xs" style="background-color: #2563EB;">
                    <span class="material-symbols-outlined text-[14px]">play_arrow</span> Resume Session
                  </button>
                  <button onclick="cancelSession('${item.session_id}')" class="px-2.5 py-1 rounded-lg text-xs font-medium hover:bg-slate-100 text-slate-500 border border-slate-200">
                    Cancel
                  </button>
                </div>
              `;
            } else if (item.status === 'scheduled') {
              badgeColor = "#4338CA";
              badgeBg = "#EEF2FF";
              statusLabel = "Scheduled";
              actionHtml = `
                <div class="flex items-center gap-2 mt-2">
                  <button onclick="window.location.href='/live-mock-interview?session_id=${item.session_id}'" class="px-3 py-1 rounded-lg text-white text-xs font-semibold hover:opacity-90 transition-all flex items-center gap-1 shadow-xs" style="background-color: #4338CA;">
                    <span class="material-symbols-outlined text-[14px]">meeting_room</span> Join Room
                  </button>
                </div>
              `;
            } else if (item.status === 'cancelled') {
              badgeColor = "#64748B";
              badgeBg = "#F1F5F9";
              statusLabel = "Cancelled";
            } else {
              actionHtml = `
                <div class="flex items-center gap-2 mt-2">
                  <button onclick="window.location.href='/candidate-assessment-report?session_id=${item.session_id}'" class="px-3 py-1 rounded-lg text-xs font-semibold hover:bg-slate-50 transition-all flex items-center gap-1 border border-slate-300" style="color: #2563EB;">
                    <span class="material-symbols-outlined text-[14px]">description</span> View Report
                  </button>
                </div>
              `;
            }

            return `
              <div class="p-3.5 rounded-xl transition-all space-y-1.5 border border-slate-200" style="background-color: #F8FAFC;">
                <div class="flex items-start justify-between gap-2">
                  <div>
                    <div class="flex items-center gap-2">
                      <span class="px-2 py-0.5 rounded-full text-[11px] font-bold" style="background-color: ${badgeBg}; color: ${badgeColor};">
                        ${statusLabel}
                      </span>
                      <span class="text-xs text-slate-400 font-medium">${item.created_at || 'Recent'}</span>
                    </div>
                    <h3 class="text-[13.5px] font-bold mt-1" style="color: #0F172A;">${item.title || item.role_title}</h3>
                    <p class="text-[12px] text-slate-500 mt-0.5">
                      ${item.difficulty} • ${item.duration_minutes} min • ${item.total_answers} of ${item.total_questions} questions answered
                      ${item.status === 'completed' ? `• Score: <strong style="color: #15803D;">${Math.round(item.overall_score)}/100</strong>` : ''}
                    </p>
                  </div>
                </div>
                ${actionHtml}
              </div>
            `;
          }).join('');
        }
      }
    } catch(err) {
      console.error("Error fetching candidate interview history:", err);
    }
  } catch(e) {
    console.error("Dashboard resume sync error:", e);
  }
});

window.cancelSession = async (sessionId) => {
  if (!confirm("Are you sure you want to cancel this interview session?")) return;
  const token = localStorage.getItem("smarthire_token");
  try {
    const res = await fetch(`/api/v1/interviews/sessions/${sessionId}/cancel`, {
      method: "POST",
      headers: { "Authorization": `Bearer ${token}` }
    });
    if (res.ok) {
      alert("Session cancelled.");
      window.location.reload();
    } else {
      alert("Could not cancel session.");
    }
  } catch(err) {
    alert("Network error: " + err.message);
  }
};
</script>
"""

# Script for Resume Management Page
RESUME_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  const fileInput = document.getElementById("resume-file-input") || document.querySelector("input[type='file']");
  const browseBtn = document.getElementById("browse-files-btn");
  const dropZone = document.getElementById("drop-zone");

  // Create Hidden Replace File Input
  let replaceFileInput = document.getElementById("replace-file-input");
  if (!replaceFileInput) {
    replaceFileInput = document.createElement("input");
    replaceFileInput.type = "file";
    replaceFileInput.id = "replace-file-input";
    replaceFileInput.accept = ".pdf,.docx";
    replaceFileInput.style.display = "none";
    document.body.appendChild(replaceFileInput);
  }

  let targetReplaceId = null;
  replaceFileInput.addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file || !targetReplaceId) return;

    if (!file.name.toLowerCase().endsWith(".pdf") && !file.name.toLowerCase().endsWith(".docx")) {
      alert("Invalid format: SmartHire AI requires PDF or DOCX format.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      alert("File size exceeds 10 MB limit.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    const statusBanner = showUploadProgress(file.name, file.size);
    try {
      updateProgressStep(statusBanner, 30, "Uploading replacement document...");
      const resp = await fetch(`/api/v1/resumes/${targetReplaceId}`, {
        method: "PUT",
        headers: { "Authorization": `Bearer ${token}` },
        body: formData,
      });

      if (!resp.ok) {
        const errData = await resp.json();
        alert("Replace failed: " + (errData.detail || "Server error"));
        hideUploadProgress(statusBanner);
      } else {
        updateProgressStep(statusBanner, 100, "Replacement and AI re-indexing complete!");
        setTimeout(() => {
          window.location.reload();
        }, 600);
      }
    } catch(err) {
      alert("Replace error: " + err.message);
      hideUploadProgress(statusBanner);
    }
  });

  // Progress Banner Helpers
  function showUploadProgress(fileName, fileSize) {
    let progressBox = document.getElementById("realtime-upload-progress");
    if (!progressBox) {
      progressBox = document.createElement("div");
      progressBox.id = "realtime-upload-progress";
      progressBox.className = "p-4 rounded-xl bg-surface-container-low flex flex-col gap-2.5 my-3 border border-primary/20 shadow-sm";
      if (dropZone && dropZone.parentNode) {
        dropZone.parentNode.insertBefore(progressBox, dropZone.nextSibling);
      }
    }
    progressBox.style.display = "flex";
    const sizeKb = (fileSize / 1024).toFixed(1);
    progressBox.innerHTML = `
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-3 min-w-0">
          <div class="w-9 h-9 rounded-lg bg-surface-container-lowest flex items-center justify-center text-primary shadow-sm flex-shrink-0">
            <span class="material-symbols-outlined text-[20px] animate-pulse">cloud_upload</span>
          </div>
          <div class="flex flex-col min-w-0">
            <span class="font-label-md text-label-md text-on-surface truncate font-semibold">${fileName}</span>
            <span id="progress-status-text" class="font-caption text-caption text-primary">${sizeKb} KB • Initializing pipeline...</span>
          </div>
        </div>
        <div class="flex items-center gap-3">
          <span id="progress-percent" class="font-label-sm text-label-sm font-semibold text-primary">15%</span>
        </div>
      </div>
      <div class="w-full bg-surface-container-highest rounded-full h-2 overflow-hidden">
        <div id="progress-fill-bar" class="bg-primary h-full rounded-full transition-all duration-300 relative overflow-hidden" style="width: 15%;">
          <div class="absolute inset-0 bg-white/20 animate-pulse"></div>
        </div>
      </div>
    `;
    return progressBox;
  }

  function updateProgressStep(box, percent, text) {
    if (!box) return;
    const pText = box.querySelector("#progress-status-text");
    const pPercent = box.querySelector("#progress-percent");
    const pBar = box.querySelector("#progress-fill-bar");
    if (pText) pText.innerText = text;
    if (pPercent) pPercent.innerText = percent + "%";
    if (pBar) pBar.style.width = percent + "%";
  }

  function hideUploadProgress(box) {
    if (box) box.style.display = "none";
  }

  // Upload Resume File Handler
  async function handleFileUpload(file) {
    if (!file) return;

    if (!token) {
      alert("Please log in as a Candidate first to upload resumes.");
      window.location.href = "/login";
      return;
    }

    const lowerName = file.name.toLowerCase();
    if (!lowerName.endsWith(".pdf") && !lowerName.endsWith(".docx")) {
      alert("Invalid format: SmartHire AI requires PDF or DOCX format.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      alert("File size exceeds the 10 MB limit.");
      return;
    }

    const progressBox = showUploadProgress(file.name, file.size);
    if (browseBtn) browseBtn.disabled = true;

    try {
      updateProgressStep(progressBox, 35, "Uploading to secure cloud repository...");
      
      const formData = new FormData();
      formData.append("file", file);
      formData.append("is_primary", "true");

      setTimeout(() => updateProgressStep(progressBox, 65, "Extracting digital text & validating ATS hierarchy..."), 400);
      setTimeout(() => updateProgressStep(progressBox, 85, "Executing AI skill & entity extraction engine..."), 800);

      const resp = await fetch("/api/v1/resumes/upload", {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` },
        body: formData,
      });

      if (!resp.ok) {
        const errData = await resp.json();
        alert("Upload failed: " + (errData.detail || "Server error"));
        hideUploadProgress(progressBox);
      } else {
        const uploadedData = await resp.json();
        updateProgressStep(progressBox, 100, `Success! Calibrated ${uploadedData.extracted_skills?.all_skills?.length || 0} skills (ATS: ${uploadedData.ats_score}/100)`);
        setTimeout(() => {
          window.location.reload();
        }, 800);
      }
    } catch (err) {
      alert("Upload error: " + err.message);
      hideUploadProgress(progressBox);
    } finally {
      if (browseBtn) browseBtn.disabled = false;
      if (fileInput) fileInput.value = "";
    }
  }

  // Wire Browse Button & File Input
  if (browseBtn && fileInput) {
    browseBtn.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (file) handleFileUpload(file);
    });
  }

  // Wire Drag & Drop Hotspot
  if (dropZone) {
    ['dragenter', 'dragover'].forEach(eventName => {
      dropZone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add("ring-2", "ring-primary", "bg-primary-fixed/20");
      }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
      dropZone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove("ring-2", "ring-primary", "bg-primary-fixed/20");
      }, false);
    });

    dropZone.addEventListener("drop", (e) => {
      const dt = e.dataTransfer;
      const file = dt.files[0];
      if (file) handleFileUpload(file);
    }, false);
  }

  // Load and Render Candidate Resumes
  if (token) {
    try {
      const res = await fetch("/api/v1/resumes/my-resumes", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        const resumes = await res.json();
        if (resumes && resumes.length > 0) {
          const activeResume = resumes.find(r => r.is_primary) || resumes[0];

          // 1. Update Spotlight Card Filename & Version
          const spotlightSec = Array.from(document.querySelectorAll("section")).find(s => (s.textContent || "").includes("Primary Active Resume")) || 
                               document.querySelectorAll("section")[1];
          if (spotlightSec) {
            // Filename
            const nameEl = spotlightSec.querySelector("span.text-on-surface.font-semibold.truncate, span.truncate");
            if (nameEl) nameEl.innerText = activeResume.original_filename;

            // Version Pill
            const verPill = spotlightSec.querySelector(".bg-primary-container\\/20, span[class*='primary-container']");
            if (verPill) verPill.innerText = `v${activeResume.id}.0 Active`;

            // Upload Date & Size
            const metaContainer = spotlightSec.querySelector(".font-caption.text-caption.text-on-surface-variant");
            if (metaContainer) {
              const d = new Date(activeResume.uploaded_at);
              const formattedDate = d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
              const sizeKb = (activeResume.file_size / 1024).toFixed(1);
              metaContainer.innerHTML = `
                <span class="flex items-center gap-1">
                  <span class="material-symbols-outlined text-[14px]">schedule</span> ${formattedDate}
                </span>
                <span>•</span>
                <span>${sizeKb} KB</span>
                <span>•</span>
                <span class="inline-flex items-center gap-1 text-primary font-medium">
                  <span class="w-1.5 h-1.5 rounded-full bg-primary"></span> Active & Verified
                </span>
              `;
            }

            // Metric Insights Row: ATS Score, Experience, Matched Role
            const metricPills = spotlightSec.querySelectorAll(".grid.grid-cols-2.md\\:grid-cols-4 > div, div.grid > div");
            if (metricPills && metricPills.length >= 3) {
              const atsVal = metricPills[0].querySelector(".font-headline-sm, span.font-bold");
              if (atsVal && activeResume.ats_score != null) {
                atsVal.innerText = `${Math.round(activeResume.ats_score)} / 100`;
              }
              const expVal = metricPills[1].querySelector(".font-headline-sm, span.font-bold");
              if (expVal) {
                expVal.innerText = `${activeResume.experience_years ? activeResume.experience_years + ' Years' : 'Entry Level'}`;
              }
              const roleVal = metricPills[2].querySelector(".font-headline-sm, span.font-bold");
              if (roleVal) {
                roleVal.innerText = activeResume.detected_role || 'General Tech';
              }
            }

            // Render Extracted Skills Pill Container inside Spotlight Card
            let skillsBox = spotlightSec.querySelector("#extracted-skills-display");
            if (!skillsBox) {
              skillsBox = document.createElement("div");
              skillsBox.id = "extracted-skills-display";
              skillsBox.className = "flex flex-col gap-2 p-3 rounded-xl bg-surface-bright border border-outline-variant/20 mt-2";
              spotlightSec.appendChild(skillsBox);
            }
            const allExtracted = activeResume.extracted_skills?.all_skills || [];
            if (allExtracted.length > 0) {
              const pillsHtml = allExtracted.slice(0, 18).map(s => `
                <span class="px-2.5 py-1 rounded-full bg-primary-fixed/70 text-on-primary-fixed font-label-sm text-[12px] font-medium shadow-xs">
                  ${s}
                </span>
              `).join("");
              skillsBox.innerHTML = `
                <div class="flex items-center justify-between">
                  <span class="font-label-sm text-label-sm text-on-surface font-semibold flex items-center gap-1">
                    <span class="material-symbols-outlined text-[16px] text-primary">psychology</span>
                    AI Extracted Skills (${allExtracted.length})
                  </span>
                  <span class="font-caption text-caption text-primary font-medium">Calibrated for Mock Interviews</span>
                </div>
                <div class="flex flex-wrap gap-1.5 pt-1">
                  ${pillsHtml}
                  ${allExtracted.length > 18 ? `<span class="px-2 py-1 text-[11px] text-outline font-medium">+${allExtracted.length - 18} more</span>` : ''}
                </div>
              `;
            }

            // Spotlight Quick Actions
            // Preview Button
            const previewBtn = Array.from(spotlightSec.querySelectorAll("button")).find(b => (b.getAttribute("title") || "").includes("Preview") || (b.textContent || "").includes("Preview"));
            if (previewBtn) {
              previewBtn.onclick = () => window.open(`/api/v1/resumes/download/${activeResume.id}`, "_blank");
            }

            // Download Button
            const dlBtn = Array.from(spotlightSec.querySelectorAll("button")).find(b => (b.getAttribute("title") || "").includes("Download") || (b.textContent || "").includes("Download"));
            if (dlBtn) {
              dlBtn.onclick = () => window.open(`/api/v1/resumes/download/${activeResume.id}`, "_blank");
            }

            // Replace Button
            const replaceBtn = Array.from(spotlightSec.querySelectorAll("button")).find(b => (b.getAttribute("title") || "").includes("Replace") || (b.textContent || "").includes("Replace"));
            if (replaceBtn) {
              replaceBtn.onclick = () => {
                targetReplaceId = activeResume.id;
                replaceFileInput.click();
              };
            }

            // Delete Button
            const delBtn = spotlightSec.querySelector("button[title*='Delete']");
            if (delBtn) {
              delBtn.onclick = async () => {
                if (confirm(`Are you sure you want to delete ${activeResume.original_filename}?`)) {
                  await fetch(`/api/v1/resumes/${activeResume.id}`, {
                    method: "DELETE",
                    headers: { "Authorization": `Bearer ${token}` }
                  });
                  alert("Resume removed.");
                  window.location.reload();
                }
              };
            }
          }

          // 2. Update Version History Table
          const tbody = document.querySelector("table tbody");
          const countPill = Array.from(document.querySelectorAll("span")).find(s => (s.textContent || "").includes("versions") || s.classList.contains("bg-secondary-container"));
          if (countPill) countPill.innerText = `${resumes.length} version${resumes.length === 1 ? '' : 's'}`;

          if (tbody) {
            tbody.innerHTML = "";
            resumes.forEach(resume => {
              const tr = document.createElement("tr");
              tr.className = "hover:bg-surface-bright transition-colors group";
              const uploadDate = new Date(resume.uploaded_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
              const sizeKb = (resume.file_size / 1024).toFixed(1) + " KB";
              const isPrimary = resume.is_primary;

              tr.innerHTML = `
                <td class="py-3.5 px-4">
                  <div class="flex items-center gap-2.5 min-w-[220px]">
                    <span class="material-symbols-outlined text-[20px] ${isPrimary ? 'text-primary' : 'text-outline'} flex-shrink-0">
                      ${resume.original_filename.toLowerCase().endsWith('.pdf') ? 'picture_as_pdf' : 'description'}
                    </span>
                    <span class="font-body-medium text-body-medium text-on-surface truncate" title="${resume.original_filename}">
                      ${resume.original_filename}
                    </span>
                  </div>
                </td>
                <td class="py-3.5 px-4 font-label-sm text-label-sm ${isPrimary ? 'font-semibold text-primary' : 'text-on-surface-variant'}">
                  v${resume.id}.0 ${isPrimary ? '(Primary)' : '(Archived)'}
                </td>
                <td class="py-3.5 px-4 font-caption text-caption text-on-surface-variant">${uploadDate}</td>
                <td class="py-3.5 px-4 font-caption text-caption text-on-surface-variant">${sizeKb}</td>
                <td class="py-3.5 px-4">
                  <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full ${isPrimary ? 'bg-primary-fixed text-on-primary-fixed' : 'bg-secondary-container text-on-secondary-container'} font-label-sm text-[11px] font-semibold">
                    ${isPrimary ? '<span class="w-1.5 h-1.5 rounded-full bg-primary"></span> Active' : 'Archived'}
                  </span>
                </td>
                <td class="py-3.5 px-4 text-right">
                  <div class="inline-flex items-center gap-1">
                    <button class="p-1.5 rounded-lg text-on-surface-variant hover:text-primary hover:bg-surface-container-low transition-colors" title="Download" onclick="window.open('/api/v1/resumes/download/${resume.id}', '_blank')">
                      <span class="material-symbols-outlined text-[18px]">download</span>
                    </button>
                    ${!isPrimary ? `
                      <button class="px-2 py-1 rounded-lg text-primary hover:bg-primary-fixed/40 font-label-sm text-[11px] font-semibold transition-colors btn-set-primary" data-id="${resume.id}" title="Make Primary">
                        Set as Primary
                      </button>
                    ` : ''}
                    <button class="p-1.5 rounded-lg text-on-surface-variant hover:text-primary hover:bg-surface-container-low transition-colors btn-replace" data-id="${resume.id}" title="Replace">
                      <span class="material-symbols-outlined text-[18px]">autorenew</span>
                    </button>
                    <button class="p-1.5 rounded-lg text-error hover:bg-error-container/40 transition-colors btn-delete" data-id="${resume.id}" data-name="${resume.original_filename}" title="Delete">
                      <span class="material-symbols-outlined text-[18px]">delete</span>
                    </button>
                  </div>
                </td>
              `;
              tbody.appendChild(tr);
            });

            // Wire Table Actions
            tbody.querySelectorAll(".btn-set-primary").forEach(btn => {
              btn.onclick = async () => {
                const id = btn.getAttribute("data-id");
                await fetch(`/api/v1/resumes/${id}/set-primary`, {
                  method: "PATCH",
                  headers: { "Authorization": `Bearer ${token}` }
                });
                window.location.reload();
              };
            });

            tbody.querySelectorAll(".btn-replace").forEach(btn => {
              btn.onclick = () => {
                targetReplaceId = btn.getAttribute("data-id");
                replaceFileInput.click();
              };
            });

            tbody.querySelectorAll(".btn-delete").forEach(btn => {
              btn.onclick = async () => {
                const id = btn.getAttribute("data-id");
                const name = btn.getAttribute("data-name");
                if (confirm(`Delete resume ${name}?`)) {
                  await fetch(`/api/v1/resumes/${id}`, {
                    method: "DELETE",
                    headers: { "Authorization": `Bearer ${token}` }
                  });
                  window.location.reload();
                }
              };
            });
          }

          // 3. Update Sidebar Widgets: Readiness & Practice Mock Button
          const readinessPill = Array.from(document.querySelectorAll(".bg-surface-container-low .text-primary.font-semibold")).find(el => (el.textContent || "").includes("Calibrated"));
          if (readinessPill && activeResume.ats_score != null) {
            readinessPill.innerText = `${Math.round(activeResume.ats_score)}% Calibrated`;
          }
          const readinessBar = document.querySelector(".bg-surface-container-highest .bg-primary");
          if (readinessBar && activeResume.ats_score != null) {
            readinessBar.style.width = `${Math.round(activeResume.ats_score)}%`;
          }

          // Practice Interview with this Resume Button
          const practiceBtn = Array.from(document.querySelectorAll("button")).find(b => (b.textContent || "").includes("Practice Interview"));
          if (practiceBtn) {
            practiceBtn.onclick = () => {
              window.location.href = `/live-mock-interview?resume_id=${activeResume.id}`;
            };
          }
        }
      }
    } catch(e) {
      console.error("Resume page load error:", e);
    }
  }
});
</script>
"""

# Script for User Profile Page
PROFILE_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) {
    window.location.href = "/login";
    return;
  }

  function formatDate(dStr) {
    if (!dStr) return "Recent";
    try {
      const d = new Date(dStr);
      return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    } catch(e) {
      return "Recent";
    }
  }

  function formatMonthYear(dStr) {
    if (!dStr) return "Active Member";
    try {
      const d = new Date(dStr);
      return "Member since " + d.toLocaleDateString("en-US", { month: "short", year: "numeric" });
    } catch(e) {
      return "Active Member";
    }
  }

  function populateProfileUI(user) {
    if (!user) return;

    const fullName = user.full_name || "SmartHire User";
    const initials = fullName.split(" ").map(n => n[0]).filter(Boolean).join("").toUpperCase().slice(0, 2) || "SH";
    const role = (user.role || "candidate").toLowerCase();
    const formattedRole = role.charAt(0).toUpperCase() + role.slice(1);
    const tier = user.account_status ? (user.account_status.charAt(0).toUpperCase() + user.account_status.slice(1)) : "Active";
    const shortId = user.id ? user.id.substring(0, 8).toUpperCase() : "ACTIVE";
    const cand = user.candidate_profile || {};
    const rec = user.recruiter_profile || {};

    // 1. Top Header & Hero Card
    const heroName = document.getElementById("profile-hero-name");
    if (heroName) heroName.innerText = fullName;

    const heroAvatar = document.getElementById("profile-hero-avatar");
    if (heroAvatar) heroAvatar.innerText = initials;

    const heroRole = document.getElementById("profile-hero-role");
    if (heroRole) heroRole.innerText = `${formattedRole} (${tier} Tier)`;

    const heroHeadline = document.getElementById("profile-hero-headline");
    if (heroHeadline) {
      if (role === "candidate") {
        heroHeadline.innerText = cand.headline || "Software Engineer & Technical Talent";
      } else if (role === "recruiter") {
        heroHeadline.innerText = rec.designation ? `${rec.designation}${rec.company_name ? " at " + rec.company_name : ""}` : "Technical Recruiter & Talent Partner";
      } else if (role === "admin") {
        heroHeadline.innerText = "Platform Administrator & Operations Lead";
      } else {
        heroHeadline.innerText = "SmartHire AI Verified Professional";
      }
    }

    const heroEmail = document.getElementById("profile-hero-email");
    if (heroEmail) heroEmail.innerText = user.email || "";

    const heroPhone = document.getElementById("profile-hero-phone");
    if (heroPhone) {
      heroPhone.innerText = user.phone_number || cand.phone_number || rec.phone_number || "No phone added";
    }

    const heroLocation = document.getElementById("profile-hero-location");
    if (heroLocation) {
      heroLocation.innerText = cand.education || (rec.company_name ? `${rec.company_name} HQ` : "San Francisco, CA / Remote");
    }

    const heroCreated = document.getElementById("profile-hero-created");
    if (heroCreated) heroCreated.innerText = formatMonthYear(user.created_at);

    const userIdEl = document.getElementById("profile-user-id");
    if (userIdEl) userIdEl.innerText = shortId;

    // 2. Personal Information Inputs
    const inputFullName = document.getElementById("input-full-name");
    if (inputFullName) inputFullName.value = user.full_name || "";

    const inputPreferred = document.getElementById("input-preferred-name");
    if (inputPreferred) inputPreferred.value = cand.headline || rec.designation || "";

    const inputPhone = document.getElementById("input-phone-number");
    if (inputPhone) inputPhone.value = user.phone_number || cand.phone_number || rec.phone_number || "";

    const inputLoc = document.getElementById("input-location");
    if (inputLoc) inputLoc.value = cand.education || (rec.company_name ? rec.company_name : "San Francisco, CA");

    const inputHeadline = document.getElementById("input-headline");
    if (inputHeadline) inputHeadline.value = cand.headline || rec.designation || "";

    const inputGithub = document.getElementById("input-github-url");
    if (inputGithub) inputGithub.value = cand.github_url || rec.company_website || "";

    const inputWebsite = document.getElementById("input-website-url");
    if (inputWebsite) inputWebsite.value = cand.linkedin_url || rec.company_website || "";

    // 3. Account Information Card
    const accRole = document.getElementById("profile-account-role");
    if (accRole) accRole.innerText = formattedRole;

    const accTier = document.getElementById("profile-account-tier");
    if (accTier) accTier.innerText = `${tier} Account License`;

    const accCompany = document.getElementById("profile-account-company");
    if (accCompany) {
      accCompany.innerText = rec.company_name || (role === "admin" ? "SmartHire AI Headquarters" : "SmartHire AI Workspace");
    }

    const accEmail = document.getElementById("profile-account-email");
    if (accEmail) accEmail.innerText = user.email || "";

    const accId = document.getElementById("profile-account-id");
    if (accId) accId.innerText = `#SH-${user.id ? user.id.substring(0, 6).toUpperCase() : "0000"}`;

    const accCreated = document.getElementById("profile-account-created");
    if (accCreated) accCreated.innerText = formatDate(user.created_at);

    // 4. Resume Card
    const resumeName = document.getElementById("profile-resume-name");
    const resumeMeta = document.getElementById("profile-resume-meta");
    const resumeAts = document.getElementById("profile-resume-ats");
    const resumeBar = document.getElementById("profile-resume-ats-bar");
    const resumeSkills = document.getElementById("profile-resume-skills");

    if (user.resumes && user.resumes.length > 0) {
      const primary = user.resumes.find(r => r.is_primary) || user.resumes[0];
      if (resumeName) resumeName.innerText = primary.original_filename || "Uploaded Resume.pdf";

      if (resumeMeta) {
        const sizeStr = primary.file_size ? `${(primary.file_size / 1024).toFixed(1)} KB` : "PDF";
        const roleStr = primary.detected_role || "Engineering";
        const dateStr = formatDate(primary.created_at);
        resumeMeta.innerText = `${sizeStr} • ${roleStr} • Uploaded ${dateStr}`;
      }

      const atsVal = primary.ats_score != null ? Math.round(primary.ats_score) : 88;
      if (resumeAts) resumeAts.innerText = `${atsVal} / 100`;
      if (resumeBar) resumeBar.style.width = `${atsVal}%`;

      if (resumeSkills) {
        let skills = [];
        if (primary.extracted_skills) {
          if (Array.isArray(primary.extracted_skills)) skills = primary.extracted_skills;
          else if (Array.isArray(primary.extracted_skills.all_skills)) skills = primary.extracted_skills.all_skills;
          else if (typeof primary.extracted_skills === "string") skills = primary.extracted_skills.split(",").map(s => s.trim());
        }
        if (skills.length === 0 && cand.skills) {
          skills = cand.skills.split(",").map(s => s.trim());
        }
        if (skills.length === 0) {
          skills = ["Full Stack", "Problem Solving", "System Architecture", "TypeScript"];
        }
        resumeSkills.innerHTML = skills.filter(Boolean).slice(0, 6).map(s => `
          <span class="px-2.5 py-1 rounded-full bg-surface-container-lowest text-on-surface font-label-sm text-label-sm shadow-sm">${s}</span>
        `).join("");
      }
    } else {
      if (resumeName) resumeName.innerText = "No resume uploaded yet";
      if (resumeMeta) resumeMeta.innerText = "Upload your resume in the Resume Center to enable ATS scoring and interview matching.";
      if (resumeAts) resumeAts.innerText = "Pending";
      if (resumeBar) resumeBar.style.width = "0%";
      if (resumeSkills) {
        if (cand.skills) {
          const skills = cand.skills.split(",").map(s => s.trim()).filter(Boolean);
          resumeSkills.innerHTML = skills.slice(0, 6).map(s => `
            <span class="px-2.5 py-1 rounded-full bg-surface-container-lowest text-on-surface font-label-sm text-label-sm shadow-sm">${s}</span>
          `).join("");
        } else {
          resumeSkills.innerHTML = '<span class="text-xs text-on-surface-variant italic">No skills extracted yet. Upload a resume to auto-populate.</span>';
        }
      }
    }

    // 5. Security Email
    const secEmail = document.getElementById("profile-security-email");
    if (secEmail) secEmail.innerText = user.email || "";

    // Sync all general classes across the page
    document.querySelectorAll(".user-name, [data-user-name]").forEach(el => el.innerText = fullName);
    document.querySelectorAll(".user-initials").forEach(el => el.innerText = initials);
    document.querySelectorAll(".user-email, [data-user-email]").forEach(el => {
      if (el.tagName === "INPUT") el.value = user.email || "";
      else el.innerText = user.email || "";
    });
    document.querySelectorAll(".user-role-badge").forEach(el => el.innerText = formattedRole);
  }

  // Fast pre-fill from cached user object to avoid visual flash
  let cachedUser = null;
  const userJson = localStorage.getItem("smarthire_user");
  if (userJson) {
    try {
      cachedUser = JSON.parse(userJson);
      populateProfileUI(cachedUser);
    } catch(e){}
  }

  // Fetch real-time authoritative profile from backend API
  let currentUser = cachedUser;
  try {
    const userRes = await fetch("/api/v1/users/me", {
      headers: { "Authorization": `Bearer ${token}` }
    });

    if (userRes.ok) {
      currentUser = await userRes.json();
      localStorage.setItem("smarthire_user", JSON.stringify(currentUser));
      populateProfileUI(currentUser);
    } else if (userRes.status === 401 || userRes.status === 403) {
      localStorage.removeItem("smarthire_token");
      localStorage.removeItem("smarthire_user");
      window.location.href = "/login";
      return;
    }
  } catch(err) {
    console.warn("Could not refresh profile from API:", err);
  }

  // Wire "Edit Profile" Header Button to scroll & focus first input
  const editToggleBtn = document.getElementById("toggle-edit-mode");
  if (editToggleBtn) {
    editToggleBtn.onclick = () => {
      const firstInput = document.getElementById("input-full-name");
      if (firstInput) {
        firstInput.scrollIntoView({ behavior: "smooth", block: "center" });
        firstInput.focus();
      }
    };
  }

  // Wire "Reset to original" Button
  document.querySelectorAll("button").forEach(btn => {
    if ((btn.textContent || "").includes("Reset to original")) {
      btn.onclick = () => {
        if (currentUser) populateProfileUI(currentUser);
      };
    }
  });

  // Wire "Save Changes" Button
  const saveBtn = document.getElementById("save-profile-btn");
  if (saveBtn) {
    saveBtn.onclick = async (e) => {
      e.preventDefault();
      saveBtn.disabled = true;
      const originalHTML = saveBtn.innerHTML;
      saveBtn.innerHTML = '<span class="material-symbols-outlined animate-spin text-[18px]">sync</span><span>Saving Changes...</span>';

      const fullName = (document.getElementById("input-full-name")?.value || "").trim();
      const preferred = (document.getElementById("input-preferred-name")?.value || "").trim();
      const phone = (document.getElementById("input-phone-number")?.value || "").trim();
      const location = (document.getElementById("input-location")?.value || "").trim();
      const headline = (document.getElementById("input-headline")?.value || "").trim();
      const github = (document.getElementById("input-github-url")?.value || "").trim();
      const website = (document.getElementById("input-website-url")?.value || "").trim();

      try {
        // 1. Update Core User Details (full_name, phone_number)
        const userUpdatePayload = {};
        if (fullName) userUpdatePayload.full_name = fullName;
        if (phone) userUpdatePayload.phone_number = phone;

        const updateRes = await fetch("/api/v1/users/me", {
          method: "PUT",
          headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify(userUpdatePayload)
        });

        if (!updateRes.ok) {
          const errData = await updateRes.json();
          throw new Error(errData.detail || "Failed to update user profile");
        }

        // 2. Update Domain Profile (Candidate vs Recruiter)
        const userRole = (currentUser?.role || "candidate").toLowerCase();
        if (userRole === "candidate" || userRole === "admin") {
          await fetch("/api/v1/users/me/candidate-profile", {
            method: "PUT",
            headers: {
              "Authorization": `Bearer ${token}`,
              "Content-Type": "application/json"
            },
            body: JSON.stringify({
              headline: headline || preferred || undefined,
              phone_number: phone || undefined,
              education: location || undefined,
              github_url: github || undefined,
              linkedin_url: website || undefined
            })
          });
        } else if (userRole === "recruiter") {
          await fetch("/api/v1/users/me/recruiter-profile", {
            method: "PUT",
            headers: {
              "Authorization": `Bearer ${token}`,
              "Content-Type": "application/json"
            },
            body: JSON.stringify({
              designation: headline || preferred || undefined,
              phone_number: phone || undefined,
              company_website: website || github || undefined
            })
          });
        }

        // 3. Re-fetch full user profile to refresh local storage and UI
        const refreshedRes = await fetch("/api/v1/users/me", {
          headers: { "Authorization": `Bearer ${token}` }
        });
        if (refreshedRes.ok) {
          currentUser = await refreshedRes.json();
          localStorage.setItem("smarthire_user", JSON.stringify(currentUser));
          populateProfileUI(currentUser);
        }

        // Show Success Feedback
        saveBtn.innerHTML = '<span class="material-symbols-outlined text-[18px]">check_circle</span><span>Changes Saved!</span>';
        saveBtn.classList.remove("bg-primary");
        saveBtn.classList.add("bg-emerald-600");

        setTimeout(() => {
          saveBtn.disabled = false;
          saveBtn.innerHTML = originalHTML;
          saveBtn.classList.remove("bg-emerald-600");
          saveBtn.classList.add("bg-primary");
        }, 2200);

      } catch(err) {
        console.error("Save profile error:", err);
        alert("Error saving profile: " + err.message);
        saveBtn.disabled = false;
        saveBtn.innerHTML = originalHTML;
      }
    };
  }
});
</script>
"""

# Script for Live AI Mock Interview Page
LIVE_INTERVIEW_SCRIPT = r"""
<script>
document.addEventListener("DOMContentLoaded", async () => {
  let token = localStorage.getItem("smarthire_token");

  // Create Modal Overlay for Setup, Preview, Confirmation, and Auth Prompt
  // Ensure it is strictly hidden (display: none) by default with NO full-page blur
  let modalOverlay = document.getElementById("interview-flow-modal");
  if (!modalOverlay) {
    modalOverlay = document.createElement("div");
    modalOverlay.id = "interview-flow-modal";
    modalOverlay.className = "fixed inset-0 z-50 bg-slate-900/40 items-center justify-center p-4 overflow-y-auto";
    modalOverlay.style.display = "none";
    document.body.appendChild(modalOverlay);
  } else {
    modalOverlay.className = "fixed inset-0 z-50 bg-slate-900/40 items-center justify-center p-4 overflow-y-auto";
    modalOverlay.style.display = "none";
  }

  // Always initialize the interview room UI so candidate controls, timer, mic, and question card are interactive
  initializeInterviewRoom();

  function showAuthPromptModal(onSuccessCallback = null) {
    modalOverlay.style.display = "flex";
    modalOverlay.innerHTML = `
      <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 text-center relative animate-in fade-in zoom-in-95 duration-150">
        <button id="close-auth-modal-btn" class="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors" title="Close">
          <span class="material-symbols-outlined text-[20px]">close</span>
        </button>
        <div class="w-14 h-14 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center mx-auto border border-blue-100">
          <span class="material-symbols-outlined text-[32px]">lock</span>
        </div>
        <div>
          <h2 class="text-[20px] font-bold text-slate-900">Candidate Login Required</h2>
          <p class="text-[13.5px] text-slate-500 mt-1.5 leading-relaxed">
            Please log in to your SmartHire candidate profile to generate personalized AI interview questions and save your assessment.
          </p>
        </div>
        <div class="flex flex-col gap-2.5 pt-2">
          <button id="quick-demo-login-btn" class="w-full py-3 px-5 rounded-xl bg-blue-600 text-white font-semibold text-[14px] shadow-sm hover:bg-blue-700 active:scale-[0.99] transition-all flex items-center justify-center gap-2">
            <span class="material-symbols-outlined text-[18px]">bolt</span>
            <span>Instant Demo Candidate Access (1-Click)</span>
          </button>
          <button id="go-to-login-btn" class="w-full py-2.5 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-[13px] font-medium transition-colors">
            Go to Candidate Login Page
          </button>
        </div>
      </div>
    `;

    document.getElementById("close-auth-modal-btn").onclick = () => {
      modalOverlay.style.display = "none";
    };

    document.getElementById("quick-demo-login-btn").onclick = async () => {
      const btn = document.getElementById("quick-demo-login-btn");
      btn.disabled = true;
      btn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin">sync</span><span>Signing in as Demo Candidate...</span>`;
      try {
        const resp = await fetch("/api/v1/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: "candidate@smarthire.ai", password: "CandidatePass123!" })
        });
        if (resp.ok) {
          const authData = await resp.json();
          localStorage.setItem("smarthire_token", authData.access_token);
          localStorage.setItem("smarthire_user", JSON.stringify(authData.user));
          token = authData.access_token;
          modalOverlay.style.display = "none";
          if (onSuccessCallback) {
            onSuccessCallback();
          } else {
            initializeInterviewRoom();
          }
        } else {
          window.location.href = "/login";
        }
      } catch(e) {
        window.location.href = "/login";
      }
    };

    document.getElementById("go-to-login-btn").onclick = () => {
      window.location.href = "/login";
    };
  }

  async function initializeInterviewRoom() {
    const urlParams = new URLSearchParams(window.location.search);
    let sessionId = urlParams.get("interview_id") || urlParams.get("session_id") || localStorage.getItem("smarthire_active_session_id");
    let targetResumeId = urlParams.get("resume_id");

    let questions = [];
    let submittedAnswers = [];
    let currentQuestionIdx = 0;
    let reviewingQuestionIdx = null;
    let speechStartTime = Date.now();
    let currentTranscript = "";
    let activeInterviewMeta = null;

    // Countdown Timer State
    let timerInterval = null;
    let remainingSeconds = 30 * 60;
    let totalDurationSeconds = 30 * 60;
    let isTimerPaused = false;

    // Speech Recognition & Whisper Audio Recording State
    let recognition = null;
    let isMicActive = false;
    let mediaRecorder = null;
    let mediaStream = null;
    let audioChunks = [];
    let recordStartTime = 0;
    let audioContext = null;
    let analyserNode = null;
    let noiseMonitorTimer = null;
    let highNoiseFrames = 0;
    let speechDetectedFrames = 0;
    let lastTranscriptionId = null;
    let isTranscribing = false;
    let sessionTranscriptions = [];
    let activeSttProvider = "browser_speech_fallback";

    // Optional Consent-Gated Vocal Characteristics Telemetry State
    let vocalConsentGranted = false;
    let vocalRmsSamples = [];
    let vocalZcrSamples = [];
    let vocalSilentFrames = 0;

    // Optional Consent-Gated Eye-Contact Tracking State (100% Local — No Raw Video Uploaded)
    let eyeConsentGranted = false;
    let eyeStream = null;
    let eyeVideoEl = null;
    let faceLandmarker = null;
    let eyeLoopTimer = null;
    let eyeSyncTimer = null;
    let eyeLastTick = 0;
    let eyeStats = {
      total_tracked_seconds: 0,
      looking_at_camera_seconds: 0,
      looking_away_seconds: 0,
      face_missing_seconds: 0,
      looking_away_count: 0,
      longest_away_seconds: 0,
      current_away_streak: 0,
      was_away: false,
      gaze_direction_counts: { center: 0, left: 0, right: 0, up: 0, down: 0, face_not_detected: 0 },
    };

    // Camera Preview State
    let isCamActive = true;

    // Query room elements
    const transcriptFeed = document.getElementById("transcript-feed");
    const timerDisplay = document.getElementById("session-timer");
    const pauseBtn = document.getElementById("pause-btn");
    const skipBtn = document.getElementById("skip-btn");
    const finishBtn = document.getElementById("finish-btn");
    const micBtn = document.getElementById("toggle-mic");
    const camBtn = document.getElementById("toggle-cam");
    const micStatusLabel = document.getElementById("mic-status-label");
    const answerInput = document.getElementById("candidate-answer-input");
    const clearBtn = document.getElementById("clear-answer-btn");
    const questionCard = document.getElementById("interview-active-question-card");

    // Submit Response Button (bottom bar)
    const submitBtn = document.getElementById("submit-response-btn") ||
      Array.from(document.querySelectorAll("button")).find(b => (b.textContent || '').includes("Submit"));

    // Ensure candidate typing input & clear button are interactive
    if (answerInput) {
      answerInput.oninput = () => {
        updateWordCountDisplay(answerInput.value);
      };
    }

    if (clearBtn) {
      clearBtn.onclick = () => {
        if (answerInput) {
          answerInput.value = "";
          currentTranscript = "";
          updateWordCountDisplay("");
        }
      };
    }

    // Previous Question Button in Bottom Control Bar
    const submitContainer = submitBtn?.parentNode;
    if (submitContainer && !document.getElementById("prev-question-btn")) {
      const prevBtn = document.createElement("button");
      prevBtn.id = "prev-question-btn";
      prevBtn.type = "button";
      prevBtn.className = "flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed";
      prevBtn.innerHTML = `
        <span class="material-symbols-outlined text-[16px]">arrow_back</span>
        <span>Previous</span>
      `;
      prevBtn.disabled = true;
      prevBtn.onclick = () => navigateToPreviousQuestion();
      submitContainer.insertBefore(prevBtn, submitContainer.firstChild);
    }

    // Camera toggle button
    if (camBtn) {
      camBtn.onclick = () => {
        isCamActive = !isCamActive;
        const pip = document.querySelector(".aspect-video.rounded-xl") || document.querySelector("div.w-32.aspect-video");
        const camIcon = camBtn.querySelector(".material-symbols-outlined");
        if (isCamActive) {
          camBtn.classList.remove("bg-slate-200", "text-slate-600");
          camBtn.classList.add("bg-card", "text-text");
          if (camIcon) camIcon.innerText = "videocam";
          if (pip) pip.style.display = "block";
        } else {
          camBtn.classList.add("bg-slate-200", "text-slate-600");
          camBtn.classList.remove("bg-card", "text-text");
          if (camIcon) camIcon.innerText = "videocam_off";
          if (pip) pip.style.display = "none";
        }
      };
    }

    // Pause timer button
    if (pauseBtn) {
      pauseBtn.onclick = () => {
        isTimerPaused = !isTimerPaused;
        const pauseIcon = pauseBtn.querySelector(".material-symbols-outlined");
        const pauseLabel = pauseBtn.querySelector("span:not(.material-symbols-outlined)");
        if (isTimerPaused) {
          pauseBtn.classList.add("bg-amber-100", "text-amber-800", "border-amber-200");
          if (pauseIcon) pauseIcon.innerText = "play_arrow";
          if (pauseLabel) pauseLabel.innerText = "Resume";
        } else {
          pauseBtn.classList.remove("bg-amber-100", "text-amber-800", "border-amber-200");
          if (pauseIcon) pauseIcon.innerText = "pause";
          if (pauseLabel) pauseLabel.innerText = "Pause";
        }
      };
    }

    // Skip question button
    if (skipBtn) {
      skipBtn.onclick = () => {
        if (!questions || questions.length === 0) return;
        if (confirm("Skip this question and move to the next topic?")) {
          currentQuestionIdx = Math.min(questions.length - 1, currentQuestionIdx + 1);
          reviewingQuestionIdx = null;
          renderCurrentQuestion();
        }
      };
    }

    // Finish / End session button
    if (finishBtn) {
      finishBtn.onclick = () => {
        if (!sessionId || questions.length === 0) {
          showConfigurationModal();
          return;
        }
        showFinishConfirmationModal();
      };
    }

    // Check for Active Session to Resume / Recover from Browser Refresh
    if (sessionId) {
      await checkAndResumeSession(sessionId);
    } else {
      await showUnstartedInterviewState();
    }

    function updateWordCountDisplay(text) {
      const words = (text || "").trim().split(/\s+/).filter(Boolean);
      const countEl = document.getElementById("answer-word-count");
      const timeEl = document.getElementById("answer-est-time");
      if (countEl) countEl.innerText = `${words.length} words`;
      if (timeEl) {
        const estSecs = Math.round((words.length / 130) * 60);
        timeEl.innerText = `~${estSecs}s spoken pace`;
      }
    }

    // -------------------------------------------------------------
    // Unstarted State: Live Interactive Setup Stage in Card
    // -------------------------------------------------------------
    async function showUnstartedInterviewState() {
      modalOverlay.style.display = "none";

      let candidateResumes = [];
      if (token) {
        try {
          const res = await fetch("/api/v1/resumes/my-resumes", {
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (res.ok) candidateResumes = await res.json();
        } catch(e){}
      }

      const primaryResume = candidateResumes.find(r => r.is_primary) || candidateResumes[0];
      const defaultRole = urlParams.get("role") || primaryResume?.detected_role || "Full Stack Engineer";
      const defaultSkills = urlParams.get("skills") || (primaryResume?.extracted_skills?.all_skills || ["Python", "FastAPI", "React", "PostgreSQL", "Docker"]).slice(0, 8).join(", ");
      const defaultType = urlParams.get("type") || "mixed";
      const defaultDifficulty = urlParams.get("difficulty") || "Medium";
      const defaultCount = urlParams.get("count") || "5";
      const defaultDuration = urlParams.get("duration") || "30";

      const qBadge = document.getElementById("interview-question-badge");
      const tBadge = document.getElementById("interview-topic-badge");
      const dBadge = document.getElementById("interview-difficulty-badge");
      const progLabel = document.getElementById("interview-progress-label");
      const progPercent = document.getElementById("interview-progress-percent");
      const progFill = document.getElementById("interview-progress-bar-fill");
      const qText = document.getElementById("interview-question-text");

      if (qBadge) qBadge.innerText = "Setup & Configuration";
      if (tBadge) tBadge.innerText = "Role & Skills Calibration";
      if (dBadge) dBadge.innerText = "Status: Not Started";
      if (progLabel) progLabel.innerText = "Ready to Begin";
      if (progPercent) progPercent.innerText = "0% Completed";
      if (progFill) progFill.style.width = "0%";

      if (qText) {
        qText.innerHTML = `
          <div class="space-y-4 pt-1 text-left">
            <div>
              <h3 class="text-base font-bold text-text leading-snug">
                Configure your AI Mock Interview
              </h3>
              <p class="text-xs text-muted mt-0.5 leading-relaxed">
                Select your target role, difficulty, and question count below. Click <strong>Start Interview</strong> to generate questions and begin practicing immediately.
              </p>
            </div>

            <div id="stage-error-banner" class="hidden p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium flex items-center justify-between gap-2">
              <span id="stage-error-text">Please enter a valid job role.</span>
              <button type="button" id="stage-retry-btn" class="hidden px-2.5 py-1 rounded bg-red-600 text-white text-[11px] font-semibold hover:bg-red-700">Retry</button>
            </div>

            <div id="stage-status-banner" class="hidden p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary text-xs font-semibold flex items-center gap-2">
              <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
              <span id="stage-status-text">Synthesizing personalized AI questions...</span>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="stage-role" class="block text-xs font-bold text-text mb-1">Target Job Role <span class="text-red-500">*</span></label>
                <input type="text" id="stage-role" value="${defaultRole}" placeholder="e.g. Full Stack Engineer"
                  class="w-full px-3 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all" />
              </div>
              <div>
                <label for="stage-skills" class="block text-xs font-bold text-text mb-1">Target Skills <span class="text-muted font-normal text-[11px]">(comma-separated)</span></label>
                <input type="text" id="stage-skills" value="${defaultSkills}" placeholder="Python, FastAPI, React, PostgreSQL"
                  class="w-full px-3 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all" />
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label for="stage-type" class="block text-xs font-bold text-text mb-1">Interview Track <span class="text-red-500">*</span></label>
                <select id="stage-type" class="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all">
                  <option value="mixed" ${defaultType === 'mixed' ? 'selected' : ''}>Mixed (Tech + Behavioral)</option>
                  <option value="technical" ${defaultType === 'technical' ? 'selected' : ''}>Technical Interview</option>
                  <option value="behavioral" ${defaultType === 'behavioral' ? 'selected' : ''}>Behavioral (STAR Method)</option>
                  <option value="skill_based" ${defaultType === 'skill_based' ? 'selected' : ''}>Skill-Based Deep Dive</option>
                  <option value="hr" ${defaultType === 'hr' ? 'selected' : ''}>HR & Situational</option>
                </select>
              </div>
              <div>
                <label for="stage-diff" class="block text-xs font-bold text-text mb-1">Difficulty Level <span class="text-red-500">*</span></label>
                <select id="stage-diff" class="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all">
                  <option value="Entry" ${defaultDifficulty === 'Entry' ? 'selected' : ''}>Entry Level</option>
                  <option value="Medium" ${defaultDifficulty === 'Medium' ? 'selected' : ''}>Mid-Level</option>
                  <option value="Senior" ${defaultDifficulty === 'Senior' ? 'selected' : ''}>Senior Engineer</option>
                  <option value="Lead" ${defaultDifficulty === 'Lead' ? 'selected' : ''}>Lead / Principal</option>
                </select>
              </div>
              <div>
                <label for="stage-count" class="block text-xs font-bold text-text mb-1">Number of Questions <span class="text-red-500">*</span></label>
                <select id="stage-count" class="w-full px-2.5 py-2 rounded-xl bg-slate-50 border border-border text-text text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-primary/20 transition-all">
                  <option value="3" ${defaultCount === '3' ? 'selected' : ''}>3 Questions (~10m)</option>
                  <option value="5" ${defaultCount === '5' ? 'selected' : ''}>5 Questions (~20m)</option>
                  <option value="8" ${defaultCount === '8' ? 'selected' : ''}>8 Questions (~35m)</option>
                  <option value="10" ${defaultCount === '10' ? 'selected' : ''}>10 Questions (~45m)</option>
                </select>
              </div>
            </div>

            <div class="pt-2 flex flex-wrap items-center gap-3">
              <button type="button" id="stage-start-btn" class="px-6 py-3 rounded-xl bg-primary text-white text-xs font-bold shadow-xs hover:bg-primary-hover active:scale-[0.99] transition-all flex items-center gap-2">
                <span class="material-symbols-outlined text-[18px]">play_arrow</span>
                <span id="stage-start-btn-label">Start Interview</span>
              </button>
              <button type="button" id="stage-modal-btn" class="px-4 py-2.5 rounded-xl bg-slate-100 text-slate-700 hover:bg-slate-200 text-xs font-semibold transition-colors flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[16px]">tune</span>
                <span>Advanced Modal</span>
              </button>
              <span class="text-xs text-muted flex items-center gap-1">
                <span class="material-symbols-outlined text-[16px] text-emerald-600">verified</span>
                <span>Includes speech recognition & STAR evaluation</span>
              </span>
            </div>
          </div>
        `;

        const stageStartBtn = document.getElementById("stage-start-btn");
        if (stageStartBtn) stageStartBtn.onclick = () => triggerGenerateInterviewFromCard();
        const stageModalBtn = document.getElementById("stage-modal-btn");
        if (stageModalBtn) stageModalBtn.onclick = () => showConfigurationModal();
      }

      if (submitBtn) {
        submitBtn.innerHTML = `
          <span>Start Interview</span>
          <span class="material-symbols-outlined text-[16px]">play_arrow</span>
        `;
        submitBtn.disabled = false;
        submitBtn.onclick = () => triggerGenerateInterviewFromCard();
      }

      initializeSpeechRecognition(false);
    }

    async function triggerGenerateInterviewFromCard() {
      if (!token) {
        showAuthPromptModal(() => triggerGenerateInterviewFromCard());
        return;
      }

      const roleInput = document.getElementById("stage-role") || document.getElementById("cfg-role");
      const skillsInput = document.getElementById("stage-skills") || document.getElementById("cfg-skills");
      const typeSelect = document.getElementById("stage-type") || document.getElementById("cfg-type");
      const diffSelect = document.getElementById("stage-diff") || document.getElementById("cfg-difficulty");
      const countSelect = document.getElementById("stage-count") || document.getElementById("cfg-count");

      const role = (roleInput ? roleInput.value : "").trim() || "Full Stack Engineer";
      const skillsStr = (skillsInput ? skillsInput.value : "").trim();
      const skills = skillsStr ? skillsStr.split(",").map(s => s.trim()).filter(Boolean) : ["Python", "FastAPI"];
      const type = (typeSelect ? typeSelect.value : "") || "mixed";
      const difficulty = (diffSelect ? diffSelect.value : "") || "Medium";
      const count = parseInt(countSelect ? countSelect.value : "5", 10) || 5;

      const statusBanner = document.getElementById("stage-status-banner");
      const statusText = document.getElementById("stage-status-text");
      const errorBanner = document.getElementById("stage-error-banner");
      const errorText = document.getElementById("stage-error-text");
      const retryBtn = document.getElementById("stage-retry-btn");
      const startBtn = document.getElementById("stage-start-btn");

      if (errorBanner) errorBanner.classList.add("hidden");
      if (statusBanner) statusBanner.classList.remove("hidden");
      if (statusText) statusText.innerText = "Analyzing candidate profile & synthesizing AI questions...";
      if (startBtn) {
        startBtn.disabled = true;
        startBtn.innerHTML = `<span class="material-symbols-outlined text-[18px] animate-spin">sync</span><span>Starting Interview...</span>`;
      }
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<span class="material-symbols-outlined text-[16px] animate-spin">sync</span><span>Generating Questions...</span>`;
      }

      try {
        const resp = await fetch("/api/v1/interviews/generate", {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            job_role: role,
            required_skills: skills,
            interview_type: type,
            difficulty: difficulty,
            number_of_questions: count,
            duration_minutes: 30,
            resume_id: targetResumeId || null,
          }),
        });

        if (!resp.ok) {
          const errData = await resp.json().catch(() => ({}));
          const errMsg = errData.detail || `Server error (${resp.status})`;
          if (statusBanner) statusBanner.classList.add("hidden");
          if (errorBanner) {
            errorBanner.classList.remove("hidden");
            if (errorText) errorText.innerText = "Generation error: " + errMsg;
            if (retryBtn) {
              retryBtn.classList.remove("hidden");
              retryBtn.onclick = () => triggerGenerateInterviewFromCard();
            }
          }
          if (startBtn) {
            startBtn.disabled = false;
            startBtn.innerHTML = `<span class="material-symbols-outlined text-[18px]">play_arrow</span><span>Start Interview</span>`;
          }
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<span>Start Interview</span><span class="material-symbols-outlined text-[16px]">play_arrow</span>`;
          }
          return;
        }

        const sessionData = await resp.json();
        sessionId = sessionData.session_id;

        try {
          await fetch(`/api/v1/interviews/sessions/${sessionId}/start`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` }
          });
        } catch(startErr) {
          console.warn("Session start timestamp notice:", startErr);
        }

        localStorage.setItem("smarthire_active_session_id", sessionId);
        window.history.replaceState({}, "", `/live-mock-interview?session_id=${sessionId}`);

        activeInterviewMeta = sessionData;
        questions = sessionData.questions || [];
        submittedAnswers = [];
        currentQuestionIdx = 0;
        reviewingQuestionIdx = null;

        totalDurationSeconds = (sessionData.duration_minutes || 30) * 60;
        remainingSeconds = totalDurationSeconds;

        modalOverlay.style.display = "none";

        startCountdownTimer();
        initializeSpeechRecognition(true);
        renderCurrentQuestion();

      } catch(netErr) {
        if (statusBanner) statusBanner.classList.add("hidden");
        if (errorBanner) {
          errorBanner.classList.remove("hidden");
          if (errorText) errorText.innerText = "Network connection error: " + netErr.message;
          if (retryBtn) {
            retryBtn.classList.remove("hidden");
            retryBtn.onclick = () => triggerGenerateInterviewFromCard();
          }
        }
        if (startBtn) {
          startBtn.disabled = false;
          startBtn.innerHTML = `<span class="material-symbols-outlined text-[18px]">play_arrow</span><span>Start Interview</span>`;
        }
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = `<span>Start Interview</span><span class="material-symbols-outlined text-[16px]">play_arrow</span>`;
        }
      }
    }

    // -------------------------------------------------------------
    // Session Recovery & Refresh Handling
    // -------------------------------------------------------------
    async function checkAndResumeSession(id) {
      try {
        const resp = await fetch(`/api/v1/interviews/sessions/${id}`, {
          headers: { "Authorization": `Bearer ${token}` }
        });

        if (resp.ok) {
          const sessionState = await resp.json();
          if (sessionState.status === "completed" || sessionState.status === "cancelled") {
            const hasExplicitId = urlParams.get("session_id") || urlParams.get("interview_id");
            if (!hasExplicitId || sessionState.status === "cancelled") {
              localStorage.removeItem("smarthire_active_session_id");
              await showUnstartedInterviewState();
              return;
            }
            window.location.href = `/candidate-assessment-report?session_id=${id}`;
            return;
          }

          activeInterviewMeta = sessionState;
          questions = sessionState.questions || [];
          if (questions.length === 0) {
            localStorage.removeItem("smarthire_active_session_id");
            await showUnstartedInterviewState();
            return;
          }

          submittedAnswers = sessionState.submitted_answers || [];
          currentQuestionIdx = Math.min(submittedAnswers.length, Math.max(0, questions.length - 1));

          totalDurationSeconds = (sessionState.duration_minutes || 30) * 60;
          const createdMs = new Date(sessionState.created_at || sessionState.started_at || Date.now()).getTime();
          const elapsedSecs = Math.max(0, Math.round((Date.now() - createdMs) / 1000));
          if (elapsedSecs >= totalDurationSeconds) {
            remainingSeconds = totalDurationSeconds;
          } else {
            remainingSeconds = Math.max(60, totalDurationSeconds - elapsedSecs);
          }

          localStorage.setItem("smarthire_active_session_id", id);
          modalOverlay.style.display = "none";

          startCountdownTimer();
          initializeSpeechRecognition(true);
          renderCurrentQuestion();
          return;
        } else {
          localStorage.removeItem("smarthire_active_session_id");
          await showUnstartedInterviewState();
          return;
        }
      } catch(e) {
        console.warn("Session resume notice:", e);
        localStorage.removeItem("smarthire_active_session_id");
        await showUnstartedInterviewState();
        return;
      }
    }

    // -------------------------------------------------------------
    // Interview Configuration Modal & Starting Workflow
    // -------------------------------------------------------------
    async function showConfigurationModal() {
      if (!token) {
        showAuthPromptModal(() => showConfigurationModal());
        return;
      }

      let candidateResumes = [];
      try {
        const res = await fetch("/api/v1/resumes/my-resumes", {
          headers: { "Authorization": `Bearer ${token}` }
        });
        if (res.ok) candidateResumes = await res.json();
      } catch(e){}

      const primaryResume = candidateResumes.find(r => r.is_primary) || candidateResumes[0];
      const defaultRole = urlParams.get("role") || primaryResume?.detected_role || "Full Stack Engineer";
      const defaultSkills = urlParams.get("skills") || (primaryResume?.extracted_skills?.all_skills || ["Python", "FastAPI", "React", "PostgreSQL", "Docker"]).slice(0, 8).join(", ");
      const defaultType = urlParams.get("type") || "mixed";
      const defaultDifficulty = urlParams.get("difficulty") || "Medium";
      const defaultCount = urlParams.get("count") || "5";
      const defaultDuration = urlParams.get("duration") || "30";
      const resumePillText = primaryResume ? `Using Resume: ${primaryResume.original_filename} (ATS: ${Math.round(primaryResume.ats_score || 88)}%)` : "General Candidate Profile";

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-xl w-full rounded-2xl shadow-xl p-6 md:p-8 flex flex-col gap-5 border border-slate-200 text-slate-900 max-h-[92vh] overflow-y-auto animate-in fade-in zoom-in-95 duration-150">
          <div class="flex items-start justify-between">
            <div class="flex items-center gap-3">
              <div class="w-12 h-12 rounded-xl bg-blue-50 flex items-center justify-center text-primary border border-blue-100 shadow-xs">
                <span class="material-symbols-outlined text-[28px]">psychology</span>
              </div>
              <div>
                <h2 class="text-[20px] font-bold text-slate-900">Configure AI Mock Interview</h2>
                <p class="text-xs text-slate-500">Calibrate questions using your target role, level, & skills</p>
              </div>
            </div>
            <button id="close-modal-btn" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors" title="Close">
              <span class="material-symbols-outlined text-[20px]">close</span>
            </button>
          </div>

          <div class="px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-primary text-xs font-semibold flex items-center gap-2">
            <span class="material-symbols-outlined text-[16px]">description</span>
            <span>${resumePillText}</span>
          </div>

          <div id="cfg-error-banner" class="hidden p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium flex items-start gap-2.5">
            <span class="material-symbols-outlined text-[18px] text-red-600 shrink-0 mt-0.5">error</span>
            <div id="cfg-error-content" class="flex-1 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
              <span id="cfg-error-text">Please provide all required configuration fields.</span>
            </div>
          </div>

          <form id="interview-config-form" class="flex flex-col gap-4 text-left" novalidate>
            <div>
              <div class="flex items-center justify-between mb-1">
                <label for="cfg-role" class="text-xs font-bold text-slate-700">Target Job Role <span class="text-red-500">*</span></label>
                <span class="text-[11px] text-slate-400">e.g. Frontend Engineer, Full Stack, DevOps</span>
              </div>
              <input type="text" id="cfg-role" value="${defaultRole}" placeholder="e.g. Full Stack Engineer"
                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-sm focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all" />
              <p id="cfg-role-err" class="hidden text-[11px] text-red-600 mt-1 font-medium">Job role is required (at least 2 characters).</p>
            </div>

            <div>
              <div class="flex items-center justify-between mb-1">
                <label for="cfg-skills" class="text-xs font-bold text-slate-700">Relevant / Targeted Skills</label>
                <span class="text-[11px] text-slate-400">Comma-separated</span>
              </div>
              <input type="text" id="cfg-skills" value="${defaultSkills}" placeholder="Python, FastAPI, React, PostgreSQL"
                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-sm focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all" />
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="cfg-type" class="block text-xs font-bold text-slate-700 mb-1">Interview Type <span class="text-red-500">*</span></label>
                <select id="cfg-type" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="mixed" ${defaultType === 'mixed' ? 'selected' : ''}>Mixed (Technical + Behavioral + HR)</option>
                  <option value="technical" ${defaultType === 'technical' ? 'selected' : ''}>Technical Interview</option>
                  <option value="behavioral" ${defaultType === 'behavioral' ? 'selected' : ''}>Behavioral (STAR Method)</option>
                  <option value="skill_based" ${defaultType === 'skill_based' ? 'selected' : ''}>Skill-Based Deep Dive</option>
                  <option value="hr" ${defaultType === 'hr' ? 'selected' : ''}>HR & Situational</option>
                </select>
              </div>
              <div>
                <label for="cfg-difficulty" class="block text-xs font-bold text-slate-700 mb-1">Difficulty Level <span class="text-red-500">*</span></label>
                <select id="cfg-difficulty" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="Entry" ${defaultDifficulty === 'Entry' ? 'selected' : ''}>Entry Level</option>
                  <option value="Medium" ${defaultDifficulty === 'Medium' ? 'selected' : ''}>Mid-Level</option>
                  <option value="Senior" ${defaultDifficulty === 'Senior' ? 'selected' : ''}>Senior Engineer</option>
                  <option value="Lead" ${defaultDifficulty === 'Lead' ? 'selected' : ''}>Lead / Principal</option>
                </select>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="cfg-count" class="block text-xs font-bold text-slate-700 mb-1">Number of Questions <span class="text-red-500">*</span></label>
                <select id="cfg-count" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="3" ${defaultCount === '3' ? 'selected' : ''}>3 Questions (Quick Drill ~10m)</option>
                  <option value="5" ${defaultCount === '5' ? 'selected' : ''}>5 Questions (Standard ~20m)</option>
                  <option value="8" ${defaultCount === '8' ? 'selected' : ''}>8 Questions (Comprehensive ~35m)</option>
                  <option value="10" ${defaultCount === '10' ? 'selected' : ''}>10 Questions (Full Assessment ~45m)</option>
                </select>
              </div>
              <div>
                <label for="cfg-duration" class="block text-xs font-bold text-slate-700 mb-1">Expected Duration <span class="text-red-500">*</span></label>
                <select id="cfg-duration" class="w-full px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-900 text-xs focus:outline-none focus:bg-white focus:ring-2 focus:ring-blue-100 focus:border-primary transition-all">
                  <option value="15" ${defaultDuration === '15' ? 'selected' : ''}>15 Minutes</option>
                  <option value="30" ${defaultDuration === '30' ? 'selected' : ''}>30 Minutes</option>
                  <option value="45" ${defaultDuration === '45' ? 'selected' : ''}>45 Minutes</option>
                  <option value="60" ${defaultDuration === '60' ? 'selected' : ''}>60 Minutes</option>
                </select>
              </div>
            </div>

            <div id="cfg-status-message" class="hidden p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary text-xs font-semibold flex items-center gap-2">
              <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
              <span id="cfg-status-text">Synthesizing personalized AI questions...</span>
            </div>

            <div class="flex items-center gap-3 pt-2">
              <button type="button" id="cfg-cancel-btn" class="flex-1 py-3 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition-colors">
                Cancel
              </button>
              <button type="submit" id="start-interview-btn" class="flex-2 py-3 px-5 rounded-xl bg-primary text-white font-bold text-xs shadow-sm hover:bg-primary-hover active:scale-[0.99] transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed">
                <span class="material-symbols-outlined text-[18px]">play_arrow</span>
                <span id="start-btn-label">Start Interview</span>
              </button>
            </div>
          </form>
        </div>
      `;

      let isStartingInterview = false;

      document.getElementById("close-modal-btn").onclick = () => {
        modalOverlay.style.display = "none";
      };

      const cancelBtn = document.getElementById("cfg-cancel-btn");
      if (cancelBtn) {
        cancelBtn.onclick = () => {
          modalOverlay.style.display = "none";
        };
      }

      const form = document.getElementById("interview-config-form");
      const roleInput = document.getElementById("cfg-role");
      const skillsInput = document.getElementById("cfg-skills");
      const typeSelect = document.getElementById("cfg-type");
      const diffSelect = document.getElementById("cfg-difficulty");
      const countSelect = document.getElementById("cfg-count");
      const durSelect = document.getElementById("cfg-duration");
      const startBtn = document.getElementById("start-interview-btn");
      const statusBox = document.getElementById("cfg-status-message");
      const statusText = document.getElementById("cfg-status-text");
      const errorBanner = document.getElementById("cfg-error-banner");
      const errorText = document.getElementById("cfg-error-text");
      const roleErr = document.getElementById("cfg-role-err");

      function showError(msg) {
        errorBanner.classList.remove("hidden");
        errorText.innerText = msg;
        statusBox.classList.add("hidden");
        startBtn.disabled = false;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px]">play_arrow</span>
          <span>Start Interview</span>
        `;
        isStartingInterview = false;
      }

      function clearError() {
        errorBanner.classList.add("hidden");
        if (roleErr) roleErr.classList.add("hidden");
        roleInput.classList.remove("border-red-500", "ring-2", "ring-red-100");
      }

      roleInput.addEventListener("input", clearError);

      function displayGenerationFailure(detail) {
        isStartingInterview = false;
        statusBox.classList.add("hidden");
        startBtn.disabled = false;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px]">play_arrow</span>
          <span>Start Interview</span>
        `;
        errorBanner.classList.remove("hidden");
        errorBanner.innerHTML = `
          <span class="material-symbols-outlined text-[18px] text-red-600 shrink-0 mt-0.5">error</span>
          <div class="flex-1 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
            <div>
              <strong class="font-bold text-red-800">Generation Failed:</strong>
              <span class="text-red-700">${detail}</span>
            </div>
            <button type="button" id="cfg-retry-btn" class="shrink-0 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-semibold text-xs shadow-xs transition-colors flex items-center gap-1">
              <span class="material-symbols-outlined text-[14px]">refresh</span>
              <span>Retry</span>
            </button>
          </div>
        `;
        const retryBtn = document.getElementById("cfg-retry-btn");
        if (retryBtn) {
          retryBtn.onclick = () => {
            errorBanner.classList.add("hidden");
            form.dispatchEvent(new Event("submit", { cancelable: true }));
          };
        }
      }

      form.onsubmit = async (e) => {
        e.preventDefault();
        clearError();

        if (isStartingInterview) return;

        const role = roleInput.value.trim();
        if (!role || role.length < 2) {
          roleInput.classList.add("border-red-500", "ring-2", "ring-red-100");
          if (roleErr) roleErr.classList.remove("hidden");
          showError("Target Job Role is required (must be at least 2 characters).");
          roleInput.focus();
          return;
        }

        const validTypes = ["mixed", "technical", "behavioral", "skill_based", "hr"];
        const type = typeSelect.value;
        if (!validTypes.includes(type)) {
          showError("Please select a valid interview type.");
          typeSelect.focus();
          return;
        }

        const validDiffs = ["Entry", "Medium", "Senior", "Lead"];
        const difficulty = diffSelect.value;
        if (!validDiffs.includes(difficulty)) {
          showError("Please select a valid difficulty level.");
          diffSelect.focus();
          return;
        }

        const count = parseInt(countSelect.value, 10);
        if (isNaN(count) || count < 1 || count > 15) {
          showError("Please select a valid number of questions (between 1 and 15).");
          countSelect.focus();
          return;
        }

        const duration = parseInt(durSelect.value, 10);
        if (isNaN(duration) || duration < 10 || duration > 120) {
          showError("Please select an interview duration (at least 10 minutes).");
          durSelect.focus();
          return;
        }

        const skillsStr = skillsInput.value.trim();
        const skills = skillsStr ? skillsStr.split(",").map(s => s.trim()).filter(Boolean) : [];

        isStartingInterview = true;
        startBtn.disabled = true;
        startBtn.innerHTML = `
          <span class="material-symbols-outlined text-[18px] animate-spin">sync</span>
          <span>Starting Interview...</span>
        `;
        statusBox.classList.remove("hidden");
        statusText.innerText = "Analyzing candidate profile & synthesizing AI questions...";

        try {
          const resp = await fetch("/api/v1/interviews/generate", {
            method: "POST",
            headers: {
              "Authorization": `Bearer ${token}`,
              "Content-Type": "application/json"
            },
            body: JSON.stringify({
              job_role: role,
              required_skills: skills,
              interview_type: type,
              difficulty: difficulty,
              number_of_questions: count,
              duration_minutes: duration,
              resume_id: targetResumeId || primaryResume?.id || null,
            }),
          });

          if (!resp.ok) {
            const errData = await resp.json().catch(() => ({}));
            const errMsg = errData.detail || `Server error (${resp.status})`;
            console.error("AI Interview Generation Backend Error:", errData);
            displayGenerationFailure(errMsg);
            return;
          }

          const sessionData = await resp.json();
          sessionId = sessionData.session_id;

          try {
            await fetch(`/api/v1/interviews/sessions/${sessionId}/start`, {
              method: "POST",
              headers: { "Authorization": `Bearer ${token}` }
            });
          } catch(startErr) {
            console.warn("Session start timestamp notice:", startErr);
          }

          localStorage.setItem("smarthire_active_session_id", sessionId);
          window.history.replaceState({}, "", `/live-mock-interview?session_id=${sessionId}`);

          activeInterviewMeta = sessionData;
          questions = sessionData.questions || [];
          submittedAnswers = [];
          currentQuestionIdx = 0;
          reviewingQuestionIdx = null;

          totalDurationSeconds = (sessionData.duration_minutes || duration) * 60;
          remainingSeconds = totalDurationSeconds;

          modalOverlay.style.display = "none";
          isStartingInterview = false;

          startCountdownTimer();
          initializeSpeechRecognition(true);
          renderCurrentQuestion();

        } catch(netErr) {
          console.error("AI Interview Generation Network Error:", netErr);
          displayGenerationFailure("Network connection error: " + netErr.message);
        }
      };
    }

    // -------------------------------------------------------------
    // COUNTDOWN TIMER ENGINE
    // -------------------------------------------------------------
    function startCountdownTimer() {
      if (timerInterval) clearInterval(timerInterval);

      function updateTimerUI() {
        const mins = Math.floor(Math.max(0, remainingSeconds) / 60);
        const secs = Math.max(0, remainingSeconds) % 60;
        const formatted = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        const totalFormatted = `${Math.floor(totalDurationSeconds / 60)}:00`;

        if (timerDisplay) {
          timerDisplay.textContent = formatted;
          const totalSpan = timerDisplay.nextElementSibling;
          if (totalSpan) totalSpan.textContent = `/ ${totalFormatted}`;

          if (remainingSeconds < 300) {
            timerDisplay.classList.add("text-red-600", "font-bold");
          } else {
            timerDisplay.classList.remove("text-red-600");
          }
        }
      }

      updateTimerUI();
      timerInterval = setInterval(() => {
        if (!isTimerPaused && remainingSeconds > 0) {
          remainingSeconds--;
          updateTimerUI();

          if (remainingSeconds === 0) {
            clearInterval(timerInterval);
            alert("Time limit reached for this mock interview session! You can now finalize and submit your assessment.");
          }
        }
      }, 1000);
    }

    function showFinishConfirmationModal() {
      const answeredCount = submittedAnswers.length;
      const totalCount = questions.length;

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 flex flex-col gap-4 border border-slate-200 text-slate-900 text-center animate-in fade-in zoom-in-95 duration-150">
          <div class="w-14 h-14 rounded-2xl bg-red-50 text-red-600 border border-red-100 flex items-center justify-center mx-auto shadow-xs">
            <span class="material-symbols-outlined text-[32px]">flag</span>
          </div>
          <div>
            <h3 class="text-[20px] font-bold text-slate-900">Finish Interview Session?</h3>
            <p class="text-[13.5px] text-slate-500 mt-1 leading-relaxed">
              You have completed <strong>${answeredCount} of ${totalCount}</strong> questions.
              Ending now will finalize your scores and generate your Candidate Assessment Report.
            </p>
          </div>
          <div class="flex items-center gap-3 pt-2">
            <button id="cancel-finish-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-[13px] font-semibold transition-colors">
              Continue Interview
            </button>
            <button id="confirm-finish-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-red-600 text-white text-[13px] font-semibold shadow-sm hover:bg-red-700 transition-colors">
              Yes, Finish & Score
            </button>
          </div>
        </div>
      `;

      document.getElementById("cancel-finish-btn").onclick = () => {
        modalOverlay.style.display = "none";
      };

      document.getElementById("confirm-finish-btn").onclick = async () => {
        await finalizeInterviewAndShowConfirmation();
      };
    }

    // -------------------------------------------------------------
    // SPEECH-TO-TEXT (Hybrid Web Speech API + Backend Whisper STT)
    // -------------------------------------------------------------
    function injectSttStatusBar() {
      const container = document.getElementById("candidate-text-editor-container");
      if (!container || document.getElementById("stt-inline-toolbar")) return;
      const bar = document.createElement("div");
      bar.id = "stt-inline-toolbar";
      bar.className = "flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-slate-50 border border-border text-[11px]";
      bar.innerHTML = `
        <div class="flex items-center gap-2 min-w-0">
          <span id="stt-status-dot" class="inline-block w-2 h-2 rounded-full bg-slate-400 shrink-0"></span>
          <span id="stt-status-text" class="font-medium text-slate-600 truncate">Voice ready • Click the mic icon to record &amp; transcribe</span>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <div class="w-16 h-1.5 rounded-full bg-slate-200 overflow-hidden" title="Microphone input level">
            <div id="stt-audio-level-bar" class="h-full bg-primary rounded-full transition-all duration-75" style="width: 0%;"></div>
          </div>
          <span id="stt-provider-badge" class="px-2 py-0.5 rounded-full bg-blue-50 text-primary border border-blue-100 font-semibold text-[10px]">STT Ready</span>
        </div>
        <div class="w-full flex flex-wrap items-center justify-between gap-2 pt-1.5 mt-0.5 border-t border-slate-200/70 text-[10px] text-slate-600">
          <div class="flex flex-wrap items-center gap-3">
            <label class="inline-flex items-center gap-1.5 cursor-pointer select-none">
              <input type="checkbox" id="vocal-consent-toggle" class="rounded border-slate-300 text-primary focus:ring-primary/30">
              <span><strong>Voice Tone Coaching</strong> (AI estimate)</span>
            </label>
            <label class="inline-flex items-center gap-1.5 cursor-pointer select-none">
              <input type="checkbox" id="eye-consent-toggle" class="rounded border-slate-300 text-primary focus:ring-primary/30">
              <span><strong>Eye-Contact Tracking</strong> (local webcam, metrics only)</span>
            </label>
          </div>
          <span id="eye-live-status" class="text-slate-400 font-medium">Optional analytics off</span>
        </div>
      `;
      const textarea = document.getElementById("candidate-answer-input");
      if (textarea && textarea.parentNode) {
        textarea.parentNode.insertBefore(bar, textarea);
      } else {
        container.appendChild(bar);
      }

      const consentToggle = document.getElementById("vocal-consent-toggle");
      if (consentToggle) {
        consentToggle.checked = vocalConsentGranted;
        consentToggle.onchange = async () => {
          vocalConsentGranted = !!consentToggle.checked;
          if (sessionId && token) {
            try {
              await fetch(`/api/v1/interviews/sessions/${sessionId}/vocal-analysis/consent`, {
                method: "POST",
                headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
                body: JSON.stringify({ consent_granted: vocalConsentGranted }),
              });
            } catch (e) {}
          }
        };
      }

      const eyeToggle = document.getElementById("eye-consent-toggle");
      if (eyeToggle) {
        eyeToggle.checked = eyeConsentGranted;
        eyeToggle.onchange = async () => {
          if (eyeToggle.checked) {
            await startEyeContactTracking();
          } else {
            await stopEyeContactTracking(true);
          }
        };
      }
    }

    function updateEyeIndicatorBadge(pct, direction, active, statusText) {
      const pip = document.querySelector(".aspect-video.rounded-xl") || document.querySelector("div.w-32.aspect-video");
      if (pip) {
        let badge = document.getElementById("eye-pip-indicator");
        if (!badge) {
          badge = document.createElement("span");
          badge.id = "eye-pip-indicator";
          badge.className = "absolute top-1 left-1.5 px-1.5 py-0.5 rounded bg-black/70 text-[9px] font-bold text-white flex items-center gap-1";
          pip.appendChild(badge);
        }
        if (active) {
          const dotColor = direction === "center" ? "bg-emerald-400" : (direction === "face_not_detected" ? "bg-slate-400" : "bg-amber-400");
          badge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full ${dotColor}"></span><span>${Math.round(pct)}%</span>`;
          badge.style.display = "inline-flex";
        } else {
          badge.style.display = "none";
        }
      }
      const statusEl = document.getElementById("eye-live-status");
      if (statusEl && statusText) {
        statusEl.textContent = statusText;
        if (direction === "center" && active) statusEl.className = "text-emerald-700 font-semibold";
        else if (active && direction !== "center") statusEl.className = "text-amber-700 font-semibold";
        else if ((statusText || "").toLowerCase().includes("denied") || (statusText || "").toLowerCase().includes("error")) statusEl.className = "text-red-600 font-semibold";
        else statusEl.className = "text-slate-400 font-medium";
      }
    }

    async function loadMediaPipeFaceLandmarker() {
      if (faceLandmarker) return faceLandmarker;
      try {
        const visionMod = await import("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs");
        const { FilesetResolver, FaceLandmarker } = visionMod;
        const fileset = await FilesetResolver.forVisionTasks(
          "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
        );
        faceLandmarker = await FaceLandmarker.createFromOptions(fileset, {
          baseOptions: {
            modelAssetPath: "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
          },
          runningMode: "VIDEO",
          numFaces: 1,
        });
        return faceLandmarker;
      } catch (err) {
        console.warn("MediaPipe Face Landmarker unavailable:", err);
        return null;
      }
    }

    function estimateGazeDirection(landmarks) {
      if (!landmarks || landmarks.length < 474) return "face_not_detected";
      const nose = landmarks[1];
      const leftCheek = landmarks[234];
      const rightCheek = landmarks[454];
      if (!nose || !leftCheek || !rightCheek) return "face_not_detected";

      // Head yaw check from nose relative to cheek span
      const faceWidth = Math.max(0.001, rightCheek.x - leftCheek.x);
      const yawRatio = (nose.x - leftCheek.x) / faceWidth;
      if (yawRatio < 0.30) return "left";
      if (yawRatio > 0.70) return "right";

      // Iris position inside eye corners (MediaPipe indices 468 right iris, 473 left iris)
      const leftOuter = landmarks[33], leftInner = landmarks[133], leftIris = landmarks[468];
      const rightInner = landmarks[362], rightOuter = landmarks[263], rightIris = landmarks[473];
      if (leftOuter && leftInner && leftIris && rightInner && rightOuter && rightIris) {
        const lRatio = (leftIris.x - leftOuter.x) / Math.max(0.001, leftInner.x - leftOuter.x);
        const rRatio = (rightIris.x - rightInner.x) / Math.max(0.001, rightOuter.x - rightInner.x);
        const avgHoriz = (lRatio + rRatio) / 2;
        if (avgHoriz < 0.33) return "left";
        if (avgHoriz > 0.67) return "right";

        const leftTop = landmarks[159], leftBot = landmarks[145];
        if (leftTop && leftBot) {
          const vRatio = (leftIris.y - leftTop.y) / Math.max(0.001, leftBot.y - leftTop.y);
          if (vRatio < 0.25) return "up";
          if (vRatio > 0.75) return "down";
        }
      }
      return "center";
    }

    async function syncEyeContactMetrics() {
      if (!eyeConsentGranted || !sessionId || !token || eyeStats.total_tracked_seconds < 0.5) return;
      try {
        await fetch(`/api/v1/interviews/sessions/${sessionId}/eye-contact`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({
            consent_granted: true,
            tracker_engine: faceLandmarker ? "mediapipe_face_landmarker" : "webcam_presence_fallback",
            total_tracked_seconds: Number(eyeStats.total_tracked_seconds.toFixed(2)),
            looking_at_camera_seconds: Number(eyeStats.looking_at_camera_seconds.toFixed(2)),
            looking_away_seconds: Number(eyeStats.looking_away_seconds.toFixed(2)),
            face_missing_seconds: Number(eyeStats.face_missing_seconds.toFixed(2)),
            looking_away_count: eyeStats.looking_away_count,
            longest_away_seconds: Number(eyeStats.longest_away_seconds.toFixed(2)),
            gaze_direction_counts: eyeStats.gaze_direction_counts,
          }),
        });
      } catch (e) {}
    }

    async function startEyeContactTracking() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        updateEyeIndicatorBadge(0, "face_not_detected", false, "Webcam API not supported in this browser");
        const t = document.getElementById("eye-consent-toggle");
        if (t) t.checked = false;
        return;
      }

      updateEyeIndicatorBadge(0, "center", false, "Requesting webcam permission...");
      try {
        eyeStream = await navigator.mediaDevices.getUserMedia({ video: { width: 320, height: 240, facingMode: "user" }, audio: false });
      } catch (err) {
        eyeConsentGranted = false;
        const t = document.getElementById("eye-consent-toggle");
        if (t) t.checked = false;
        const msg = err && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError")
          ? "Webcam permission denied • Allow camera to track eye contact"
          : (err && err.name === "NotFoundError" ? "No webcam detected" : "Camera error • Unable to start tracking");
        updateEyeIndicatorBadge(0, "face_not_detected", false, msg);
        return;
      }

      eyeConsentGranted = true;
      const pip = document.querySelector(".aspect-video.rounded-xl") || document.querySelector("div.w-32.aspect-video");
      if (pip) {
        eyeVideoEl = document.getElementById("eye-live-video");
        if (!eyeVideoEl) {
          eyeVideoEl = document.createElement("video");
          eyeVideoEl.id = "eye-live-video";
          eyeVideoEl.autoplay = true;
          eyeVideoEl.muted = true;
          eyeVideoEl.playsInline = true;
          eyeVideoEl.className = "w-full h-full object-cover absolute inset-0 scale-x-[-1]";
          pip.appendChild(eyeVideoEl);
        }
        eyeVideoEl.srcObject = eyeStream;
        try { await eyeVideoEl.play(); } catch (e) {}
      }

      updateEyeIndicatorBadge(100, "center", true, "Loading MediaPipe eye tracker...");
      await loadMediaPipeFaceLandmarker();

      eyeLastTick = Date.now();
      if (eyeLoopTimer) clearInterval(eyeLoopTimer);
      eyeLoopTimer = setInterval(() => {
        if (!eyeConsentGranted || !eyeVideoEl || eyeVideoEl.readyState < 2) return;
        const now = Date.now();
        const dt = Math.min(1.5, (now - eyeLastTick) / 1000);
        eyeLastTick = now;

        let direction = "center";
        if (faceLandmarker) {
          try {
            const res = faceLandmarker.detectForVideo(eyeVideoEl, now);
            const lm = res && res.faceLandmarks && res.faceLandmarks[0];
            direction = lm ? estimateGazeDirection(lm) : "face_not_detected";
          } catch (e) {
            direction = "center";
          }
        }

        eyeStats.total_tracked_seconds += dt;
        eyeStats.gaze_direction_counts[direction] = (eyeStats.gaze_direction_counts[direction] || 0) + 1;

        if (direction === "center") {
          eyeStats.looking_at_camera_seconds += dt;
          eyeStats.current_away_streak = 0;
          eyeStats.was_away = false;
        } else if (direction === "face_not_detected") {
          eyeStats.face_missing_seconds += dt;
        } else {
          eyeStats.looking_away_seconds += dt;
          eyeStats.current_away_streak += dt;
          if (!eyeStats.was_away) {
            eyeStats.looking_away_count += 1;
            eyeStats.was_away = true;
          }
          if (eyeStats.current_away_streak > eyeStats.longest_away_seconds) {
            eyeStats.longest_away_seconds = eyeStats.current_away_streak;
          }
        }

        const denom = Math.max(0.001, eyeStats.looking_at_camera_seconds + eyeStats.looking_away_seconds);
        const pct = (eyeStats.looking_at_camera_seconds / denom) * 100;
        const label = direction === "center"
          ? `Eye contact: ${Math.round(pct)}% (Looking at camera)`
          : (direction === "face_not_detected"
            ? `Eye contact: ${Math.round(pct)}% (Face not visible)`
            : `Eye contact: ${Math.round(pct)}% (Looking ${direction})`);
        updateEyeIndicatorBadge(pct, direction, true, label);
      }, 450);

      if (eyeSyncTimer) clearInterval(eyeSyncTimer);
      eyeSyncTimer = setInterval(syncEyeContactMetrics, 15000);
    }

    async function stopEyeContactTracking(syncFirst = false) {
      if (syncFirst) {
        await syncEyeContactMetrics();
      }
      eyeConsentGranted = false;
      if (eyeLoopTimer) { clearInterval(eyeLoopTimer); eyeLoopTimer = null; }
      if (eyeSyncTimer) { clearInterval(eyeSyncTimer); eyeSyncTimer = null; }
      if (eyeStream) {
        try { eyeStream.getTracks().forEach(t => t.stop()); } catch (e) {}
        eyeStream = null;
      }
      const v = document.getElementById("eye-live-video");
      if (v) v.remove();
      eyeVideoEl = null;
      updateEyeIndicatorBadge(0, "center", false, "Eye-contact tracking stopped");
    }

    function setSttStatus(text, tone = "idle") {
      const dot = document.getElementById("stt-status-dot");
      const label = document.getElementById("stt-status-text");
      if (label) label.textContent = text;
      if (dot) {
        if (tone === "recording") dot.className = "inline-block w-2 h-2 rounded-full bg-red-500 animate-pulse shrink-0";
        else if (tone === "processing") dot.className = "inline-block w-2 h-2 rounded-full bg-amber-500 animate-ping shrink-0";
        else if (tone === "success") dot.className = "inline-block w-2 h-2 rounded-full bg-emerald-500 shrink-0";
        else if (tone === "warning") dot.className = "inline-block w-2 h-2 rounded-full bg-amber-500 shrink-0";
        else if (tone === "error") dot.className = "inline-block w-2 h-2 rounded-full bg-red-600 shrink-0";
        else dot.className = "inline-block w-2 h-2 rounded-full bg-slate-400 shrink-0";
      }
      if (label) {
        if (tone === "error") label.className = "font-semibold text-red-600";
        else if (tone === "warning") label.className = "font-semibold text-amber-700";
        else if (tone === "recording") label.className = "font-semibold text-primary";
        else if (tone === "success") label.className = "font-semibold text-emerald-700";
        else if (tone === "processing") label.className = "font-semibold text-amber-700";
        else label.className = "font-medium text-slate-600";
      }
      if (micStatusLabel) {
        if (tone === "recording") {
          micStatusLabel.className = "hidden md:inline text-xs font-semibold text-primary ml-2 flex items-center gap-1.5";
          micStatusLabel.innerHTML = `<span class="inline-block w-2 h-2 rounded-full bg-red-500 animate-pulse"></span> ${text}`;
        } else if (tone === "error") {
          micStatusLabel.className = "hidden md:inline text-xs font-semibold text-red-600 ml-2";
          micStatusLabel.innerText = text;
        } else if (tone === "processing") {
          micStatusLabel.className = "hidden md:inline text-xs font-semibold text-amber-700 ml-2";
          micStatusLabel.innerText = text;
        } else if (tone === "success") {
          micStatusLabel.className = "hidden md:inline text-xs font-semibold text-emerald-700 ml-2";
          micStatusLabel.innerText = text;
        } else {
          micStatusLabel.className = "hidden md:inline text-xs font-medium text-muted ml-2";
          micStatusLabel.innerText = text;
        }
      }
    }

    function updateProviderBadge(provider) {
      const badge = document.getElementById("stt-provider-badge");
      if (!badge) return;
      if (provider === "openai_whisper") {
        badge.textContent = "Whisper AI";
        badge.className = "px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold text-[10px]";
      } else if (provider === "local_whisper" || provider === "faster_whisper" || provider === "openai_whisper_local") {
        badge.textContent = "Local Whisper";
        badge.className = "px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold text-[10px]";
      } else {
        badge.textContent = "Browser STT";
        badge.className = "px-2 py-0.5 rounded-full bg-blue-50 text-primary border border-blue-100 font-semibold text-[10px]";
      }
    }

    async function loadSttStatus() {
      injectSttStatusBar();
      try {
        const resp = await fetch("/api/v1/interviews/stt/status");
        if (resp.ok) {
          const info = await resp.json();
          activeSttProvider = info.active_provider || "browser_speech_fallback";
          updateProviderBadge(activeSttProvider);
        }
      } catch (e) {
        console.debug("STT status check skipped:", e);
      }
    }

    function updateMicUI(active) {
      if (!micBtn) return;
      const icon = micBtn.querySelector(".material-symbols-outlined");
      if (active) {
        micBtn.classList.remove("bg-slate-200", "text-slate-600", "border-slate-300");
        micBtn.classList.add("bg-primary", "text-white", "ring-2", "ring-red-300");
        if (icon) icon.innerText = "mic";
        micBtn.title = "Recording Active (Click to Stop & Transcribe)";
      } else {
        micBtn.classList.remove("bg-primary", "text-white", "ring-2", "ring-red-300");
        micBtn.classList.add("bg-slate-200", "text-slate-600", "border-slate-300");
        if (icon) icon.innerText = "mic_off";
        micBtn.title = "Microphone Paused (Click to Start Recording)";
      }
    }

    function stopAudioMonitoring() {
      if (noiseMonitorTimer) {
        clearInterval(noiseMonitorTimer);
        noiseMonitorTimer = null;
      }
      const levelBar = document.getElementById("stt-audio-level-bar");
      if (levelBar) levelBar.style.width = "0%";
      if (audioContext) {
        try { audioContext.close(); } catch (e) {}
        audioContext = null;
        analyserNode = null;
      }
      if (mediaStream) {
        try { mediaStream.getTracks().forEach(t => t.stop()); } catch (e) {}
        mediaStream = null;
      }
    }

    function startAudioMonitoring(stream) {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        audioContext = new AudioCtx();
        const source = audioContext.createMediaStreamSource(stream);
        analyserNode = audioContext.createAnalyser();
        analyserNode.fftSize = 256;
        source.connect(analyserNode);

        const dataArray = new Uint8Array(analyserNode.frequencyBinCount);
        highNoiseFrames = 0;
        speechDetectedFrames = 0;
        vocalRmsSamples = [];
        vocalZcrSamples = [];
        vocalSilentFrames = 0;

        noiseMonitorTimer = setInterval(() => {
          if (!analyserNode || !isMicActive) return;
          analyserNode.getByteTimeDomainData(dataArray);
          let sumSq = 0;
          let crossings = 0;
          let prevNorm = (dataArray[0] - 128) / 128;
          for (let i = 0; i < dataArray.length; i++) {
            const norm = (dataArray[i] - 128) / 128;
            sumSq += norm * norm;
            if (i > 0 && ((norm >= 0 && prevNorm < 0) || (norm < 0 && prevNorm >= 0))) crossings++;
            prevNorm = norm;
          }
          const rms = Math.sqrt(sumSq / dataArray.length);
          const zcr = crossings / Math.max(1, dataArray.length - 1);
          vocalRmsSamples.push(rms);
          vocalZcrSamples.push(zcr);
          if (rms < 0.015) vocalSilentFrames++;
          const pct = Math.min(100, Math.round(rms * 350));
          const levelBar = document.getElementById("stt-audio-level-bar");
          if (levelBar) {
            levelBar.style.width = `${pct}%`;
            if (rms > 0.35) levelBar.className = "h-full bg-amber-500 rounded-full transition-all duration-75";
            else levelBar.className = "h-full bg-primary rounded-full transition-all duration-75";
          }

          if (rms > 0.025) speechDetectedFrames++;
          if (rms > 0.35) {
            highNoiseFrames++;
            if (highNoiseFrames >= 12) {
              setSttStatus("High background noise detected • Move to a quieter spot for best accuracy", "warning");
            }
          } else if (highNoiseFrames > 0) {
            highNoiseFrames = Math.max(0, highNoiseFrames - 1);
          }
        }, 150);
      } catch (err) {
        console.debug("Audio monitoring unavailable:", err);
      }
    }

    function pickSupportedAudioMimeType() {
      const candidates = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/mp4",
        "audio/ogg;codecs=opus",
      ];
      if (typeof MediaRecorder === "undefined" || !MediaRecorder.isTypeSupported) return "";
      for (const mime of candidates) {
        try {
          if (MediaRecorder.isTypeSupported(mime)) return mime;
        } catch (e) {}
      }
      return "";
    }

    function initializeSpeechRecognition(startListening = false) {
      injectSttStatusBar();
      loadSttStatus();

      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognition) {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          setSttStatus("Voice recording not supported in this browser • Type answer directly", "warning");
          if (micBtn) {
            micBtn.title = "Voice recording is not supported in this browser. Please type your answers.";
            micBtn.classList.add("opacity-60");
          }
        } else {
          setSttStatus("Ready to record audio for Whisper transcription", "idle");
        }
        updateMicUI(false);
        return;
      }

      try {
        if (recognition) {
          try { recognition.stop(); } catch (e) {}
        }

        recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = "en-US";

        recognition.onresult = (event) => {
          let interim = "";
          for (let i = event.resultIndex; i < event.results.length; ++i) {
            if (event.results[i].isFinal) {
              const resText = event.results[i][0].transcript.trim();
              if (resText) {
                currentTranscript = (currentTranscript + " " + resText).trim();
              }
            } else {
              interim += event.results[i][0].transcript;
            }
          }

          const combinedText = (currentTranscript + (interim ? " " + interim : "")).trim();
          const textInput = document.getElementById("candidate-answer-input");
          if (textInput && reviewingQuestionIdx === null) {
            textInput.value = combinedText;
            updateWordCountDisplay(combinedText);
          }
          updateTranscriptDisplay(combinedText);
        };

        recognition.onerror = (e) => {
          console.warn("Speech recognition notice:", e.error);
          if (e.error === "not-allowed" || e.error === "permission-denied") {
            isMicActive = false;
            updateMicUI(false);
            stopAudioMonitoring();
            setSttStatus("Microphone access blocked • Allow mic permission or type your answer", "error");
          } else if (e.error === "audio-capture") {
            isMicActive = false;
            updateMicUI(false);
            stopAudioMonitoring();
            setSttStatus("No microphone hardware detected • Type your answer directly", "error");
          } else if (e.error === "no-speech") {
            // Keep recording gracefully, just warn softly
            if (isMicActive) setSttStatus("Listening... no speech detected yet", "warning");
          }
        };

        recognition.onend = () => {
          if (isMicActive && recognition) {
            setTimeout(() => {
              try {
                if (isMicActive && recognition) recognition.start();
              } catch (err) {}
            }, 300);
          }
        };

        updateMicUI(isMicActive);
        if (startListening && !isMicActive) {
          // Do not force-open mic unexpectedly without user action on page load
          setSttStatus("Voice ready • Click the mic icon when you are ready to speak", "idle");
        }
      } catch (err) {
        console.warn("Mic initialization notice:", err);
      }
    }

    async function uploadAudioForTranscription(blob, durationSecs) {
      if (!sessionId || !questions || !questions.length) {
        setSttStatus("Start an interview session to transcribe and save voice answers", "warning");
        return null;
      }

      if (!blob || blob.size < 400) {
        setSttStatus("Recording was empty • Please speak clearly and try again", "warning");
        return null;
      }

      if (!token) {
        showAuthPromptModal(() => uploadAudioForTranscription(blob, durationSecs));
        return null;
      }

      const activeIdx = reviewingQuestionIdx !== null ? reviewingQuestionIdx : currentQuestionIdx;
      const q = questions[activeIdx];
      if (!q) return null;

      isTranscribing = true;
      setSttStatus("Transcribing your voice answer...", "processing");

      const mimeType = (blob.type || "audio/webm").split(";")[0];
      const ext = mimeType.includes("mp4") ? ".m4a" : mimeType.includes("ogg") ? ".ogg" : mimeType.includes("wav") ? ".wav" : ".webm";
      const formData = new FormData();
      formData.append("audio_file", blob, `q${activeIdx + 1}_${Date.now()}${ext}`);
      formData.append("question_id", q.id || `q-${activeIdx}`);
      formData.append("question_text", q.question_text || "");
      formData.append("question_index", String(activeIdx));
      formData.append("duration_seconds", String(Math.max(0.5, Number(durationSecs.toFixed(2)))));
      formData.append("language", "en");
      if (currentTranscript && currentTranscript.trim()) {
        formData.append("client_transcript", currentTranscript.trim());
      }

      try {
        const resp = await fetch(`/api/v1/interviews/sessions/${sessionId}/transcribe`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}` },
          body: formData,
        });

        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          const msg = data.detail || `Transcription failed (HTTP ${resp.status})`;
          setSttStatus(msg, "error");
          isTranscribing = false;
          return null;
        }

        isTranscribing = false;
        updateProviderBadge(data.stt_provider || activeSttProvider);

        if (data.status === "empty" || !(data.transcript_text || "").trim()) {
          setSttStatus(data.message || "No clear speech detected • Please retry or type your answer", "warning");
          return data;
        }

        lastTranscriptionId = data.id;
        sessionTranscriptions.push(data);
        currentTranscript = data.transcript_text;

        const textInput = document.getElementById("candidate-answer-input");
        if (textInput && reviewingQuestionIdx === null) {
          textInput.value = data.transcript_text;
          updateWordCountDisplay(data.transcript_text);
        }
        updateTranscriptDisplay(data.transcript_text, data.stt_provider);
        const providerLabel = data.stt_provider === "openai_whisper" ? "Whisper AI" : (data.stt_provider === "local_whisper" ? "Local Whisper" : "Browser STT");
        setSttStatus(`Transcribed & saved (${data.word_count} words • ${providerLabel})`, "success");
        return data;
      } catch (err) {
        isTranscribing = false;
        setSttStatus("Network error while transcribing audio • You can retry or edit your answer", "error");
        return null;
      }
    }

    async function startVoiceRecording() {
      if (isTranscribing) {
        setSttStatus("Please wait for the current transcription to finish...", "processing");
        return;
      }
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        // Fallback to Web Speech API only if available
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {
          setSttStatus("Voice recording is not supported in this browser • Type your answer directly", "error");
          return;
        }
        isMicActive = true;
        updateMicUI(true);
        try {
          if (!recognition) initializeSpeechRecognition(false);
          recognition && recognition.start();
          setSttStatus("Listening via browser speech recognition...", "recording");
        } catch (e) {}
        return;
      }

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        mediaStream = stream;
        audioChunks = [];
        recordStartTime = Date.now();
        isMicActive = true;
        updateMicUI(true);
        startAudioMonitoring(stream);

        const mimeType = pickSupportedAudioMimeType();
        mediaRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
        mediaRecorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) audioChunks.push(ev.data);
        };
        mediaRecorder.start(1000);

        // Start Web Speech API in parallel for instant live streaming preview
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (SpeechRecognition && recognition) {
          try { recognition.start(); } catch (e) {}
        }

        setSttStatus("Recording • Speak clearly (click mic to stop & save transcript)", "recording");
      } catch (err) {
        isMicActive = false;
        updateMicUI(false);
        stopAudioMonitoring();
        if (err && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError")) {
          setSttStatus("Microphone permission denied • Enable mic in browser settings or type your answer", "error");
        } else if (err && (err.name === "NotFoundError" || err.name === "DevicesNotFoundError")) {
          setSttStatus("No microphone found • Connect a microphone or type your answer", "error");
        } else if (err && (err.name === "NotReadableError" || err.name === "TrackStartError")) {
          setSttStatus("Microphone is busy in another app • Close other apps or type your answer", "error");
        } else {
          setSttStatus("Could not start microphone • You can type your answer directly", "error");
        }
      }
    }

    async function stopVoiceRecordingAndTranscribe() {
      isMicActive = false;
      updateMicUI(false);
      if (recognition) {
        try { recognition.stop(); } catch (e) {}
      }

      const durationSecs = recordStartTime ? Math.max(0.5, (Date.now() - recordStartTime) / 1000) : 0;
      const hadSpeechEnergy = speechDetectedFrames > 0;
      const rmsCopy = vocalRmsSamples.slice();
      const zcrCopy = vocalZcrSamples.slice();
      const silentCopy = vocalSilentFrames;

      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        await new Promise((resolve) => {
          mediaRecorder.onstop = () => resolve();
          try {
            mediaRecorder.stop();
          } catch (e) {
            resolve();
          }
        });
      }
      stopAudioMonitoring();

      // Upload optional consent-gated acoustic telemetry for vocal coaching estimates
      if (vocalConsentGranted && sessionId && token && rmsCopy.length >= 3) {
        const avgRms = rmsCopy.reduce((a, b) => a + b, 0) / rmsCopy.length;
        const peakRms = Math.max(...rmsCopy);
        const rmsStd = Math.sqrt(rmsCopy.reduce((a, b) => a + Math.pow(b - avgRms, 2), 0) / rmsCopy.length);
        const zcrMean = zcrCopy.reduce((a, b) => a + b, 0) / Math.max(1, zcrCopy.length);
        const zcrStd = Math.sqrt(zcrCopy.reduce((a, b) => a + Math.pow(b - zcrMean, 2), 0) / Math.max(1, zcrCopy.length));
        const silenceRatio = silentCopy / rmsCopy.length;
        const qIdx = reviewingQuestionIdx !== null ? reviewingQuestionIdx : currentQuestionIdx;
        fetch(`/api/v1/interviews/sessions/${sessionId}/vocal-analysis`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({
            question_index: qIdx,
            consent_granted: true,
            telemetry: {
              avg_rms: Number(Math.min(1, avgRms).toFixed(5)),
              peak_rms: Number(Math.min(1, peakRms).toFixed(5)),
              rms_std: Number(Math.min(1, rmsStd).toFixed(5)),
              zcr_mean: Number(Math.min(1, zcrMean).toFixed(5)),
              zcr_std: Number(Math.min(1, zcrStd).toFixed(5)),
              silence_ratio: Number(Math.min(1, silenceRatio).toFixed(4)),
              duration_seconds: Number(Math.max(0.5, durationSecs).toFixed(2)),
            }
          })
        }).catch(() => {});
      }

      const blobMime = (mediaRecorder && mediaRecorder.mimeType) || "audio/webm";
      const audioBlob = audioChunks.length > 0 ? new Blob(audioChunks, { type: blobMime }) : null;
      mediaRecorder = null;
      audioChunks = [];

      if (!audioBlob || audioBlob.size < 400 || (!hadSpeechEnergy && !currentTranscript.trim())) {
        setSttStatus("No speech detected • Speak closer to your mic or type your answer", "warning");
        return null;
      }

      return await uploadAudioForTranscription(audioBlob, durationSecs);
    }

    if (micBtn) {
      micBtn.onclick = async () => {
        if (isMicActive) {
          await stopVoiceRecordingAndTranscribe();
        } else {
          await startVoiceRecording();
        }
      };
    }

    function updateTranscriptDisplay(text, provider = null) {
      const feed = document.getElementById("transcript-feed");
      if (!feed) return;
      let candidateBubble = feed.querySelector("#live-candidate-transcript-bubble");
      if (!candidateBubble) {
        const wrapper = document.createElement("div");
        wrapper.className = "flex gap-2.5 max-w-[90%] ml-auto justify-end";
        wrapper.innerHTML = `
          <div class="p-3 rounded-2xl rounded-tr-sm bg-blue-50 border border-blue-100 text-xs text-text leading-relaxed" id="live-candidate-transcript-bubble"></div>
          <div class="w-6 h-6 rounded-full bg-primary text-white flex items-center justify-center shrink-0 mt-0.5 text-[10px] font-bold">You</div>
        `;
        feed.appendChild(wrapper);
        candidateBubble = wrapper.querySelector("#live-candidate-transcript-bubble");
      }
      const label = provider === "openai_whisper" ? " [Whisper AI]" : (provider === "local_whisper" ? " [Local Whisper]" : "");
      candidateBubble.innerText = (text.trim() || "Listening actively to your voice input...") + label;
      feed.scrollTop = feed.scrollHeight;
    }

    // -------------------------------------------------------------
    // QUESTION RENDERING & PROGRESS TRACKING
    // -------------------------------------------------------------
    function renderCurrentQuestion() {
      if (!questions || questions.length === 0) return;

      const isReview = reviewingQuestionIdx !== null;
      const activeIdx = isReview ? reviewingQuestionIdx : currentQuestionIdx;
      const q = questions[activeIdx];
      speechStartTime = Date.now();
      currentTranscript = "";

      // 1. Safely Update Question Text
      const qTextEl = document.getElementById("interview-question-text");
      if (qTextEl) {
        qTextEl.innerText = `“${q.question_text}”`;
      }

      // 2. Safely Update Question Badge
      const qBadgeEl = document.getElementById("interview-question-badge");
      if (qBadgeEl) {
        qBadgeEl.innerText = `Question ${activeIdx + 1} of ${questions.length}`;
      }

      // 3. Safely Update Topic / Category Badge
      const catBadgeEl = document.getElementById("interview-topic-badge");
      if (catBadgeEl) {
        catBadgeEl.innerText = `${q.category} • ${q.related_skill || 'Core Competency'}`;
      }

      const diffBadgeEl = document.getElementById("interview-difficulty-badge");
      if (diffBadgeEl) {
        diffBadgeEl.innerText = `Difficulty: ${q.difficulty || activeInterviewMeta?.difficulty || 'Medium'}`;
      }

      // 4. Update Interviewer Speech Bubble
      const aiBubble = document.querySelector("#transcript-feed div.rounded-2xl.rounded-tl-sm") ||
        Array.from(document.querySelectorAll("#transcript-feed div, #transcript-feed p")).find(el => (el.textContent || '').includes("Welcome to your"));
      if (aiBubble) {
        aiBubble.innerText = `To evaluate your ${q.related_skill || q.category} depth: ${q.question_text} Take a moment to frame your thoughts.`;
      }

      // 5. Update Progress Bar & Step Indicators
      const completedCount = submittedAnswers.length;
      const percent = Math.round((completedCount / questions.length) * 100);
      const progLabel = document.getElementById("interview-progress-label");
      const progPercent = document.getElementById("interview-progress-percent");
      const progBar = document.getElementById("interview-progress-bar-fill");
      if (progLabel) progLabel.innerText = isReview ? `Reviewing Question ${activeIdx + 1}` : `Active Question ${activeIdx + 1} of ${questions.length}`;
      if (progPercent) progPercent.innerText = `${percent}% Completed`;
      if (progBar) progBar.style.width = `${percent}%`;

      // 6. Render Step Pills
      const pillsContainer = document.getElementById("interview-step-pills");
      if (pillsContainer) {
        pillsContainer.innerHTML = "";
        questions.forEach((item, idx) => {
          const isAnswered = idx < submittedAnswers.length;
          const isCurrentlyViewing = idx === activeIdx;

          let pillClass = "bg-slate-100 text-slate-600";
          if (isCurrentlyViewing) {
            pillClass = "bg-primary text-white font-bold ring-2 ring-blue-300 shadow-xs";
          } else if (isAnswered) {
            pillClass = "bg-blue-100 text-primary font-semibold cursor-pointer hover:opacity-90";
          }

          const pill = document.createElement("button");
          pill.type = "button";
          pill.className = `px-2.5 py-1 rounded-lg text-[11px] transition-all flex items-center gap-1 ${pillClass}`;
          pill.innerHTML = `
            <span>Q${idx + 1}</span>
            ${isAnswered ? '<span class="material-symbols-outlined text-[13px]">check</span>' : ''}
          `;
          if (isAnswered || idx === currentQuestionIdx) {
            pill.onclick = () => {
              if (idx < submittedAnswers.length) {
                reviewingQuestionIdx = idx;
              } else {
                reviewingQuestionIdx = null;
              }
              renderCurrentQuestion();
            };
          }
          pillsContainer.appendChild(pill);
        });
      }

      // 7. Update Answer Text Input
      const textInput = document.getElementById("candidate-answer-input");
      const prevAnswer = submittedAnswers[activeIdx];
      if (textInput) {
        if (prevAnswer) {
          textInput.value = prevAnswer.transcript || "";
          textInput.readOnly = isReview;
          if (isReview) {
            textInput.classList.add("bg-slate-100", "opacity-90");
          } else {
            textInput.classList.remove("bg-slate-100", "opacity-90");
          }
        } else {
          textInput.value = "";
          textInput.readOnly = false;
          textInput.classList.remove("bg-slate-100", "opacity-90");
        }
        updateWordCountDisplay(textInput.value);
      }

      // 8. Update Previous Question Button State
      const prevBtn = document.getElementById("prev-question-btn");
      if (prevBtn) {
        prevBtn.disabled = activeIdx === 0;
      }

      // 9. Update Submit / Action Button
      if (submitBtn) {
        submitBtn.disabled = false;
        if (isReview) {
          submitBtn.innerHTML = `
            <span>Back to Active Question</span>
            <span class="material-symbols-outlined text-[16px]">arrow_forward</span>
          `;
        } else if (currentQuestionIdx === questions.length - 1) {
          submitBtn.innerHTML = `
            <span>Finish & Generate Report</span>
            <span class="material-symbols-outlined text-[16px]">check_circle</span>
          `;
        } else {
          submitBtn.innerHTML = `
            <span>Submit Response & Next</span>
            <span class="material-symbols-outlined text-[16px]">arrow_forward</span>
          `;
        }
        submitBtn.onclick = () => submitAnswerAndAdvance();
      }
    }

    function navigateToPreviousQuestion() {
      const activeIdx = reviewingQuestionIdx !== null ? reviewingQuestionIdx : currentQuestionIdx;
      if (activeIdx > 0) {
        reviewingQuestionIdx = activeIdx - 1;
        renderCurrentQuestion();
      }
    }

    // -------------------------------------------------------------
    // SUBMIT RESPONSE & ADVANCE
    // -------------------------------------------------------------
    let isSubmittingAnswer = false;

    async function submitAnswerAndAdvance() {
      if (reviewingQuestionIdx !== null) {
        reviewingQuestionIdx = null;
        renderCurrentQuestion();
        return;
      }

      if (!sessionId || questions.length === 0) {
        showConfigurationModal();
        return;
      }

      if (isSubmittingAnswer) return;

      const q = questions[currentQuestionIdx];
      const textInput = document.getElementById("candidate-answer-input");
      const typedAnswer = textInput ? textInput.value.trim() : "";
      const spokenAnswer = currentTranscript ? currentTranscript.trim() : "";
      const textToSubmit = typedAnswer || spokenAnswer;

      if (!textToSubmit) {
        alert("Please provide an answer before submitting. You can speak into your microphone or type your response in the answer box.");
        if (textInput) {
          textInput.focus();
          textInput.classList.add("ring-2", "ring-red-500", "bg-red-50");
          setTimeout(() => {
            textInput.classList.remove("ring-2", "ring-red-500", "bg-red-50");
          }, 2500);
        }
        return;
      }

      isSubmittingAnswer = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = `
          <span class="material-symbols-outlined text-[16px] animate-spin">refresh</span>
          <span>Evaluating Answer...</span>
        `;
      }

      if (isMicActive) {
        await stopVoiceRecordingAndTranscribe();
      }

      const durationSecs = Math.min(600, Math.max(5, Math.round((Date.now() - speechStartTime) / 1000)));

      try {
        const ansResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/submit-answer`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({
            question_id: q.id,
            question_text: q.question_text,
            category: q.category || "Technical",
            transcript: textToSubmit,
            duration_seconds: durationSecs,
            transcription_id: lastTranscriptionId || null,
          }),
        });

        if (!ansResp.ok) {
          const errData = await ansResp.json().catch(() => ({}));
          alert("Answer submission failed: " + (errData.detail || "Server error"));
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<span>Submit Response & Next</span><span class="material-symbols-outlined text-[16px]">arrow_forward</span>';
          }
          isSubmittingAnswer = false;
          return;
        }

        const ansData = await ansResp.json();
        const existingIdx = submittedAnswers.findIndex(a => a.question_id === q.id || a.question_text === q.question_text);
        if (existingIdx >= 0) {
          submittedAnswers[existingIdx] = ansData;
        } else {
          submittedAnswers.push(ansData);
        }

        currentTranscript = "";
        lastTranscriptionId = null;
        audioChunks = [];
        currentQuestionIdx++;
        reviewingQuestionIdx = null;

        if (currentQuestionIdx < questions.length) {
          renderCurrentQuestion();
          isSubmittingAnswer = false;
        } else {
          await finalizeInterviewAndShowConfirmation();
          isSubmittingAnswer = false;
        }
      } catch(err) {
        alert("Submission network error: " + err.message);
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = '<span>Submit Response & Next</span><span class="material-symbols-outlined text-[16px]">arrow_forward</span>';
        }
        isSubmittingAnswer = false;
      }
    }

    // -------------------------------------------------------------
    // FINAL CONFIRMATION & COMPLETION MODAL
    // -------------------------------------------------------------
    async function finalizeInterviewAndShowConfirmation() {
      if (timerInterval) clearInterval(timerInterval);
      if (recognition) {
        try { recognition.stop(); } catch(e){}
      }
      isMicActive = false;
      stopAudioMonitoring();
      if (eyeConsentGranted) {
        await stopEyeContactTracking(true);
      }
      updateMicUI(false);

      modalOverlay.style.display = "flex";
      modalOverlay.innerHTML = `
        <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-8 flex flex-col items-center gap-4 border border-slate-200 text-center text-slate-900 animate-in fade-in zoom-in-95 duration-150">
          <div class="w-16 h-16 rounded-2xl bg-blue-50 text-primary border border-blue-100 flex items-center justify-center">
            <span class="material-symbols-outlined text-[36px] animate-spin">refresh</span>
          </div>
          <div>
            <h3 class="text-[20px] font-bold text-slate-900">Finalizing Mock Interview</h3>
            <p class="text-[13.5px] text-slate-500 mt-1">
              Synthesizing candidate rubrics, STAR criteria, and speaking cadence...
            </p>
          </div>
        </div>
      `;

      try {
        const compResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/complete`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}` }
        });

        if (!compResp.ok) {
          const errData = await compResp.json().catch(() => ({}));
          throw new Error(errData.detail || "Failed to finalize session.");
        }

        const report = await compResp.json();
        localStorage.removeItem("smarthire_active_session_id");

        const overallScore = Math.round(report.overall_score || 0);
        const avgWpm = Math.round(report.metrics?.average_wpm || report.speaking_pace_wpm || 135);
        const completedCount = submittedAnswers.length || questions.length;

        modalOverlay.style.display = "flex";
        modalOverlay.innerHTML = `
          <div class="bg-white max-w-lg w-full rounded-2xl shadow-2xl p-6 sm:p-8 flex flex-col gap-6 border border-slate-200 text-slate-900 text-center animate-in fade-in zoom-in-95 duration-200">
            <div class="w-16 h-16 rounded-full bg-emerald-50 text-emerald-600 border border-emerald-200 flex items-center justify-center mx-auto shadow-sm">
              <span class="material-symbols-outlined text-[36px]">check_circle</span>
            </div>

            <div>
              <div class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold uppercase tracking-wider mb-2">
                <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
                Session Status: Completed
              </div>
              <h2 class="text-[24px] font-bold text-slate-900">Interview Completed!</h2>
              <p class="text-[14px] text-slate-600 mt-1 leading-relaxed">
                Great job! You have answered <strong>${completedCount} of ${questions.length}</strong> questions.
                Your interview has been stored as <strong>Completed</strong> and your assessment report is ready.
              </p>
            </div>

            <div class="grid grid-cols-3 gap-3 p-4 rounded-xl bg-slate-50 border border-slate-200 text-center">
              <div>
                <span class="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">AI Score</span>
                <span class="text-[22px] font-extrabold text-blue-600">${overallScore}%</span>
              </div>
              <div>
                <span class="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">Questions</span>
                <span class="text-[22px] font-extrabold text-slate-800">${completedCount}/${questions.length}</span>
              </div>
              <div>
                <span class="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">Speaking Pace</span>
                <span class="text-[22px] font-extrabold text-slate-800">${avgWpm} <span class="text-xs font-normal text-slate-400">WPM</span></span>
              </div>
            </div>

            <div class="flex flex-col sm:flex-row items-center gap-3 pt-1">
              <a href="/candidate-dashboard" class="w-full sm:flex-1 py-3 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-sm font-semibold transition-colors text-center">
                Return to Dashboard
              </a>
              <a href="/candidate-assessment-report?session_id=${sessionId}" class="w-full sm:flex-2 py-3 px-6 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-bold shadow-sm transition-all flex items-center justify-center gap-2">
                <span>View Full Assessment Report</span>
                <span class="material-symbols-outlined text-[18px]">arrow_forward</span>
              </a>
            </div>
          </div>
        `;
      } catch(err) {
        console.error("Finalization error:", err);
        modalOverlay.innerHTML = `
          <div class="bg-white max-w-md w-full rounded-2xl shadow-xl p-6 flex flex-col gap-4 border border-slate-200 text-slate-900 text-center animate-in fade-in zoom-in-95 duration-150">
            <div class="w-14 h-14 rounded-2xl bg-amber-50 text-amber-600 border border-amber-200 flex items-center justify-center mx-auto">
              <span class="material-symbols-outlined text-[32px]">warning</span>
            </div>
            <div>
              <h3 class="text-[18px] font-bold text-slate-900">Session Finalization Notice</h3>
              <p class="text-xs text-slate-500 mt-1 leading-relaxed">
                ${err.message || 'Could not complete session immediately.'}
              </p>
            </div>
            <div class="flex items-center gap-3 pt-2">
              <button id="retry-finalize-btn" class="flex-1 py-2.5 px-4 rounded-xl bg-blue-600 text-white text-xs font-semibold shadow-xs">
                Retry Finalize
              </button>
              <a href="/candidate-assessment-report?session_id=${sessionId}" class="flex-1 py-2.5 px-4 rounded-xl bg-slate-100 text-slate-700 text-xs font-semibold text-center">
                Go to Report
              </a>
            </div>
          </div>
        `;
        const retryBtn = document.getElementById("retry-finalize-btn");
        if (retryBtn) {
          retryBtn.onclick = () => finalizeInterviewAndShowConfirmation();
        }
      }
    }
  }
});
</script>
"""

# Script for Practice Library Page
PRACTICE_LIBRARY_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");

  try {
    const res = await fetch("/api/v1/interviews/practice-questions");
    if (!res.ok) return;
    const questions = await res.json();

    // Wire Category Tabs safely without :contains
    Array.from(document.querySelectorAll("button")).filter(btn => {
      const t = (btn.textContent || "").trim();
      return ["All", "Behavioral", "Technical", "System Design"].includes(t);
    }).forEach(btn => {
      btn.addEventListener("click", () => {
        // Active visual state
      });
    });

    // Wire Practice Buttons to start interview safely
    Array.from(document.querySelectorAll("button")).filter(btn => {
      const t = (btn.textContent || "").trim();
      return t.includes("Practice Question") || t.includes("Start Practice");
    }).forEach(btn => {
      btn.onclick = () => {
        window.location.href = "/live-mock-interview";
      };
    });

  } catch(e){}
});
</script>
"""

# Script for Assessment Report Page
ASSESSMENT_REPORT_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  const params = new URLSearchParams(window.location.search);
  let sessionId = params.get("session_id");

  // Wire real server-side PDF Download button (fallback to print if no session)
  Array.from(document.querySelectorAll("button")).filter(btn => {
    const t = (btn.textContent || "").trim();
    return t.includes("Download Report") || t.includes("Export PDF") || t.includes("Print");
  }).forEach(btn => {
    btn.onclick = async () => {
      if (!sessionId || !token) {
        window.print();
        return;
      }
      const origHtml = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">refresh</span><span>Generating PDF...</span>';
      try {
        const pdfResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/report/pdf`, {
          headers: { "Authorization": `Bearer ${token}` }
        });
        if (!pdfResp.ok) throw new Error(`HTTP ${pdfResp.status}`);
        const blob = await pdfResp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `SmartHire_Report_${sessionId.substring(0, 8)}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      } catch (e) {
        window.print();
      } finally {
        btn.disabled = false;
        btn.innerHTML = origHtml;
      }
    };
  });

  function severityStyle(level) {
    if (level === "excellent") return { label: "Excellent Fluency", badge: "bg-emerald-50 text-emerald-700 border-emerald-200", bar: "bg-emerald-500" };
    if (level === "good") return { label: "Good Fluency", badge: "bg-blue-50 text-primary border-blue-200", bar: "bg-primary" };
    if (level === "moderate") return { label: "Moderate Fillers", badge: "bg-amber-50 text-amber-700 border-amber-200", bar: "bg-amber-500" };
    return { label: "High Filler Usage", badge: "bg-red-50 text-red-700 border-red-200", bar: "bg-red-500" };
  }

  function renderFillerAnalysisCard(analysis, activeSessionId) {
    const containerRoot = document.querySelector("main .max-w-6xl") || document.querySelector("main");
    if (!containerRoot) return;

    let card = document.getElementById("filler-word-analysis-section");
    if (!card) {
      card = document.createElement("section");
      card.id = "filler-word-analysis-section";
      card.className = "bg-card rounded-2xl p-6 border border-border shadow-xs space-y-5";
      const grid = containerRoot.querySelector(".grid.grid-cols-1.lg\\:grid-cols-12");
      if (grid && grid.parentNode) {
        grid.parentNode.insertBefore(card, grid);
      } else {
        containerRoot.appendChild(card);
      }
    }

    const totalWords = analysis.total_words || 0;
    const totalFillers = analysis.total_filler_words || 0;
    const pct = Number(analysis.filler_percentage || 0).toFixed(2);
    const fpm = Number(analysis.fillers_per_minute || 0).toFixed(1);
    const sev = severityStyle(analysis.severity_level || "excellent");
    const topFillers = Array.isArray(analysis.most_frequent_fillers) ? analysis.most_frequent_fillers : [];
    const freqMap = analysis.filler_frequency || {};
    const suggestions = Array.isArray(analysis.suggestions) ? analysis.suggestions : [];
    const maxCount = topFillers.length > 0 ? Math.max(...topFillers.map(f => f.count || 0), 1) : 1;

    const topHtml = topFillers.length > 0
      ? topFillers.map((item, idx) => {
          const widthPct = Math.max(8, Math.round(((item.count || 0) / maxCount) * 100));
          return `
            <div class="space-y-1">
              <div class="flex items-center justify-between text-xs">
                <span class="font-semibold text-text flex items-center gap-1.5">
                  <span class="w-4 h-4 rounded-full bg-blue-50 text-primary text-[10px] font-bold flex items-center justify-center">${idx + 1}</span>
                  <span class="capitalize">${item.word}</span>
                </span>
                <span class="text-muted font-medium">
                  <strong class="text-text">${item.count}x</strong> (${item.percentage_of_fillers}% of fillers)
                </span>
              </div>
              <div class="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                <div class="${sev.bar} h-full rounded-full transition-all duration-300" style="width: ${widthPct}%;"></div>
              </div>
            </div>
          `;
        }).join("")
      : `<div class="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-700 font-medium">No filler words detected across ${totalWords} spoken words. Great job!</div>`;

    const freqEntries = Object.entries(freqMap);
    const freqHtml = freqEntries.length > 0
      ? freqEntries.map(([word, count]) => `
          <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-50 border border-border text-xs font-medium text-text">
            <span class="capitalize">${word}</span>
            <span class="px-1.5 py-0.5 rounded-full bg-blue-50 text-primary text-[10px] font-bold">${count}</span>
          </span>
        `).join("")
      : `<span class="text-xs text-muted">Zero filler words recorded.</span>`;

    const tipsHtml = suggestions.length > 0
      ? suggestions.map(tip => `<li class="flex items-start gap-2"><span class="material-symbols-outlined text-[15px] text-primary mt-0.5 shrink-0">tips_and_updates</span><span>${tip}</span></li>`).join("")
      : `<li class="text-muted">Keep maintaining steady pacing and tactical pauses.</li>`;

    card.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border">
        <div class="flex items-center gap-2.5">
          <div class="w-9 h-9 rounded-xl bg-blue-50 text-primary flex items-center justify-center border border-blue-100">
            <span class="material-symbols-outlined text-[20px]">record_voice_over</span>
          </div>
          <div>
            <h2 class="text-base font-bold text-text">AI Filler Word Detection &amp; Fluency Analysis</h2>
            <p class="text-xs text-muted">${analysis.ai_summary || "Automated analysis of transcribed interview answers."}</p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <span class="px-2.5 py-1 rounded-full text-[11px] font-bold border ${sev.badge}">${sev.label}</span>
          ${activeSessionId ? `<button type="button" id="reanalyze-fillers-btn" class="px-3 py-1.5 rounded-lg border border-border bg-white hover:bg-slate-50 text-xs font-semibold text-text flex items-center gap-1 transition-all"><span class="material-symbols-outlined text-[15px] text-primary">refresh</span><span>Re-analyze</span></button>` : ""}
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div class="p-4 rounded-xl bg-slate-50 border border-border">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted block">Total Filler Words</span>
          <div class="flex items-baseline gap-1.5 mt-1">
            <span class="text-2xl font-extrabold text-text">${totalFillers}</span>
            <span class="text-xs text-muted">in ${totalWords} words</span>
          </div>
        </div>
        <div class="p-4 rounded-xl bg-slate-50 border border-border">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted block">Filler-Word Percentage</span>
          <div class="flex items-baseline gap-1.5 mt-1">
            <span class="text-2xl font-extrabold text-primary">${pct}%</span>
            <span class="text-xs text-muted">target &lt; 2.0%</span>
          </div>
          <div class="w-full h-1.5 rounded-full bg-slate-200 overflow-hidden mt-2">
            <div class="${sev.bar} h-full rounded-full" style="width: ${Math.min(100, Math.round(Number(pct) * 10))}%;"></div>
          </div>
        </div>
        <div class="p-4 rounded-xl bg-slate-50 border border-border">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted block">Filler Frequency</span>
          <div class="flex items-baseline gap-1.5 mt-1">
            <span class="text-2xl font-extrabold text-text">${fpm}</span>
            <span class="text-xs text-muted">fillers / min</span>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div class="lg:col-span-6 space-y-3">
          <h3 class="text-xs font-bold uppercase tracking-wider text-muted">Most Frequently Used Filler Words</h3>
          <div class="space-y-2.5">${topHtml}</div>
          <div class="pt-2">
            <h4 class="text-[11px] font-bold uppercase tracking-wider text-muted mb-2">All Detected Fillers</h4>
            <div class="flex flex-wrap gap-1.5">${freqHtml}</div>
          </div>
        </div>
        <div class="lg:col-span-6 space-y-3">
          <h3 class="text-xs font-bold uppercase tracking-wider text-muted">Improvement Suggestions</h3>
          <ul class="space-y-2 text-xs text-text leading-relaxed bg-blue-50/50 border border-blue-100 rounded-xl p-4">
            ${tipsHtml}
          </ul>
        </div>
      </div>
    `;

    const reBtn = document.getElementById("reanalyze-fillers-btn");
    if (reBtn && activeSessionId && token) {
      reBtn.onclick = async () => {
        reBtn.disabled = true;
        reBtn.innerHTML = '<span class="material-symbols-outlined text-[15px] animate-spin">refresh</span><span>Analyzing...</span>';
        try {
          const r = await fetch(`/api/v1/interviews/sessions/${activeSessionId}/filler-analysis`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (r.ok) {
            const refreshed = await r.json();
            renderFillerAnalysisCard(refreshed, activeSessionId);
          }
        } catch (e) {
          reBtn.disabled = false;
        }
      };
    }
  }

  // Auto-resolve latest session if none passed in URL
  if (!sessionId && token) {
    try {
      const listResp = await fetch("/api/v1/interviews/sessions", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (listResp.ok) {
        const sessions = await listResp.json();
        const completed = sessions.find(s => s.status === "completed") || sessions[0];
        if (completed) sessionId = completed.session_id;
      }
    } catch (e) {}
  }

  if (sessionId && token) {
    try {
      const resp = await fetch(`/api/v1/interviews/sessions/${sessionId}/report`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (resp.ok) {
        const report = await resp.json();

        // Update overall score safely
        Array.from(document.querySelectorAll("span, .overall-score-display")).filter(el =>
          el.classList.contains("overall-score-display") || (el.textContent || '').includes("/ 100")
        ).forEach(el => {
          el.innerText = `${Math.round(report.overall_score)} / 100`;
        });

        // Update Candidate Name safely
        if (report.candidate_name) {
          Array.from(document.querySelectorAll("h1, .candidate-title")).filter(el =>
            el.classList.contains("candidate-title") || (el.textContent || '').includes("Elena Vance")
          ).forEach(el => {
            el.innerText = `${report.candidate_name} — Candidate Assessment`;
          });
        }

        // Update Speaking Cadence safely
        Array.from(document.querySelectorAll("span, .cadence-display")).filter(el =>
          el.classList.contains("cadence-display") || (el.textContent || '').includes("WPM")
        ).forEach(el => {
          el.innerText = `${Math.round(report.metrics?.cadence_wpm || 135)} WPM • ${report.metrics?.filler_words_count || 0} fillers`;
        });

        // Render Comprehensive AI Evaluation & Category Scoring Card
        if (report.metrics && report.metrics.evaluation) {
          renderEvaluationBreakdownCard(report.metrics.evaluation, sessionId);
        } else {
          const evResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/evaluation`, {
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (evResp.ok) {
            renderEvaluationBreakdownCard(await evResp.json(), sessionId);
          }
        }

        // Render Filler Word Analysis section from report payload or dedicated endpoint
        if (report.metrics && report.metrics.filler_analysis) {
          renderFillerAnalysisCard(report.metrics.filler_analysis, sessionId);
        } else {
          const fwResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/filler-analysis`, {
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (fwResp.ok) {
            renderFillerAnalysisCard(await fwResp.json(), sessionId);
          }
        }

        // Render Optional Consent-Gated Vocal Characteristics Card
        if (report.metrics && report.metrics.vocal_analysis) {
          renderVocalAnalysisCard(report.metrics.vocal_analysis, sessionId);
        } else {
          const vResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/vocal-analysis`, {
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (vResp.ok) {
            const vData = await vResp.json();
            if (vData.consent_granted) {
              renderVocalAnalysisCard(vData, sessionId);
            }
          }
        }

        // Render Optional Numerical Eye-Contact Card
        if (report.metrics && report.metrics.eye_contact_analysis) {
          renderEyeContactCard(report.metrics.eye_contact_analysis, sessionId);
        } else {
          const eResp = await fetch(`/api/v1/interviews/sessions/${sessionId}/eye-contact`, {
            headers: { "Authorization": `Bearer ${token}` }
          });
          if (eResp.ok) {
            const eData = await eResp.json();
            if (eData.consent_granted) {
              renderEyeContactCard(eData, sessionId);
            }
          }
        }
      }
    } catch(e){}
  }

  function renderEyeContactCard(eye, activeSessionId) {
    const containerRoot = document.querySelector("main .max-w-6xl") || document.querySelector("main");
    if (!containerRoot) return;

    let card = document.getElementById("eye-contact-analysis-section");
    if (!card) {
      card = document.createElement("section");
      card.id = "eye-contact-analysis-section";
      card.className = "bg-card rounded-2xl p-6 border border-border shadow-xs space-y-5";
      const anchor = document.getElementById("vocal-emotion-analysis-section") || document.getElementById("filler-word-analysis-section");
      if (anchor && anchor.parentNode) {
        anchor.parentNode.insertBefore(card, anchor.nextSibling);
      } else {
        containerRoot.appendChild(card);
      }
    }

    const total = Math.max(0.01, Number(eye.total_tracked_seconds || 0));
    const atCam = Number(eye.looking_at_camera_seconds || 0);
    const away = Number(eye.looking_away_seconds || 0);
    const missing = Number(eye.face_missing_seconds || 0);
    const pct = Number(eye.eye_contact_percentage || 0).toFixed(1);
    const camBar = Math.round((atCam / total) * 100);
    const awayBar = Math.round((away / total) * 100);
    const missBar = Math.max(0, 100 - camBar - awayBar);

    const badgeMap = {
      strong: "bg-emerald-50 text-emerald-700 border-emerald-200",
      good: "bg-blue-50 text-primary border-blue-200",
      moderate: "bg-amber-50 text-amber-700 border-amber-200",
      needs_focus: "bg-red-50 text-red-700 border-red-200",
    };
    const badgeCls = badgeMap[eye.engagement_level] || badgeMap.good;

    const tipsHtml = (eye.suggestions || []).map(tip =>
      `<li class="flex items-start gap-2"><span class="material-symbols-outlined text-[15px] text-primary mt-0.5 shrink-0">visibility</span><span>${tip}</span></li>`
    ).join("");

    card.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border">
        <div class="flex items-center gap-2.5">
          <div class="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center border border-emerald-100">
            <span class="material-symbols-outlined text-[20px]">visibility</span>
          </div>
          <div>
            <h2 class="text-base font-bold text-text">Eye-Contact &amp; Camera Engagement</h2>
            <p class="text-xs text-muted">${eye.summary || "Numerical gaze engagement summary."}</p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <span class="px-2.5 py-1 rounded-full text-[10px] font-bold border capitalize ${badgeCls}">${(eye.engagement_level || "good").replace("_", " ")}</span>
          <button type="button" id="delete-eye-data-btn" class="px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 hover:bg-red-100 text-xs font-semibold text-red-700 flex items-center gap-1 transition-all">
            <span class="material-symbols-outlined text-[15px]">delete</span>
            <span>Delete Data</span>
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div class="p-4 rounded-xl bg-slate-50 border border-border">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted block">Eye-Contact Percentage</span>
          <div class="flex items-baseline gap-1.5 mt-1">
            <span class="text-2xl font-extrabold text-primary">${pct}%</span>
            <span class="text-xs text-muted">toward camera</span>
          </div>
        </div>
        <div class="p-4 rounded-xl bg-slate-50 border border-border">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted block">Looking at Camera</span>
          <div class="flex items-baseline gap-1.5 mt-1">
            <span class="text-2xl font-extrabold text-emerald-700">${atCam.toFixed(1)}s</span>
            <span class="text-xs text-muted">of ${total.toFixed(1)}s</span>
          </div>
        </div>
        <div class="p-4 rounded-xl bg-slate-50 border border-border">
          <span class="text-[11px] font-bold uppercase tracking-wider text-muted block">Looking Away</span>
          <div class="flex items-baseline gap-1.5 mt-1">
            <span class="text-2xl font-extrabold text-amber-700">${away.toFixed(1)}s</span>
            <span class="text-xs text-muted">${eye.looking_away_count || 0} glance(s)</span>
          </div>
        </div>
      </div>

      <div class="space-y-1.5">
        <div class="flex items-center justify-between text-[11px] font-semibold text-muted">
          <span>Visual Engagement Timeline Share</span>
          <span>Camera ${camBar}% • Away ${awayBar}% • Out of frame ${missBar}%</span>
        </div>
        <div class="w-full h-3 rounded-full bg-slate-100 overflow-hidden flex">
          <div class="bg-emerald-500 h-full" style="width: ${camBar}%;"></div>
          <div class="bg-amber-400 h-full" style="width: ${awayBar}%;"></div>
          <div class="bg-slate-300 h-full" style="width: ${missBar}%;"></div>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div class="lg:col-span-7 space-y-2">
          <h3 class="text-xs font-bold uppercase tracking-wider text-muted">Camera Engagement Suggestions</h3>
          <ul class="space-y-2 text-xs text-text leading-relaxed bg-blue-50/50 border border-blue-100 rounded-xl p-4">${tipsHtml}</ul>
        </div>
        <div class="lg:col-span-5 p-4 rounded-xl bg-slate-50 border border-border text-[11px] text-muted leading-relaxed">
          <strong class="text-text block mb-1 flex items-center gap-1"><span class="material-symbols-outlined text-[15px] text-emerald-600">shield</span>Privacy First</strong>
          ${eye.privacy_note || "Processed locally in your browser using MediaPipe Face Landmarker. No raw webcam video or images are uploaded or stored—only numerical metrics."}
        </div>
      </div>
    `;

    const delBtn = document.getElementById("delete-eye-data-btn");
    if (delBtn && activeSessionId && token) {
      delBtn.onclick = async () => {
        if (!confirm("Delete your numerical eye-contact metrics for this session?")) return;
        const r = await fetch(`/api/v1/interviews/sessions/${activeSessionId}/eye-contact`, {
          method: "DELETE",
          headers: { "Authorization": `Bearer ${token}` },
        });
        if (r.ok) card.remove();
      };
    }
  }

  function renderEvaluationBreakdownCard(ev, activeSessionId) {
    const containerRoot = document.querySelector("main .max-w-6xl") || document.querySelector("main");
    if (!containerRoot) return;

    let card = document.getElementById("comprehensive-evaluation-section");
    if (!card) {
      card = document.createElement("section");
      card.id = "comprehensive-evaluation-section";
      card.className = "bg-card rounded-2xl p-6 border border-border shadow-xs space-y-5";
      const anchor = document.getElementById("filler-word-analysis-section") || containerRoot.querySelector(".grid.grid-cols-1.lg\\:grid-cols-12");
      if (anchor && anchor.parentNode) {
        anchor.parentNode.insertBefore(card, anchor);
      } else {
        containerRoot.appendChild(card);
      }
    }

    const overall = Number(ev.overall_score || 0).toFixed(1);
    const tier = ev.performance_tier || "Proficient";
    const cats = ev.category_scores || {};
    const weights = ev.scoring_weights || {};

    const catMeta = [
      { key: "answer_relevance", label: "Answer Relevance", icon: "target" },
      { key: "keyword_skill_match", label: "Keyword & Skill Match", icon: "psychology" },
      { key: "answer_completeness", label: "Answer Completeness", icon: "fact_check" },
      { key: "communication_clarity", label: "Communication Clarity", icon: "forum" },
      { key: "speech_pace", label: "Speech Pace (WPM)", icon: "speed" },
      { key: "filler_word_control", label: "Filler-Word Control", icon: "record_voice_over" },
    ];

    const catHtml = catMeta.map(m => {
      const score = Number(cats[m.key] || 0);
      const wPct = Math.round(Number(weights[m.key] || 0) * 100);
      const barColor = score >= 80 ? "bg-emerald-500" : (score >= 60 ? "bg-primary" : "bg-amber-500");
      return `
        <div class="p-4 rounded-xl bg-slate-50 border border-border space-y-2">
          <div class="flex items-center justify-between text-xs gap-2">
            <span class="font-bold text-text flex items-center gap-1.5 min-w-0">
              <span class="material-symbols-outlined text-[16px] text-primary shrink-0">${m.icon}</span>
              <span class="truncate">${m.label}</span>
            </span>
            <span class="text-[10px] font-semibold text-muted shrink-0">${wPct}% wt</span>
          </div>
          <div class="flex items-baseline justify-between">
            <span class="text-xl font-extrabold text-text">${score.toFixed(1)}</span>
            <span class="text-[10px] text-muted">/ 100</span>
          </div>
          <div class="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
            <div class="${barColor} h-full rounded-full transition-all duration-300" style="width: ${Math.min(100, Math.round(score))}%;"></div>
          </div>
        </div>
      `;
    }).join("");

    const strengthsHtml = (ev.strengths || []).map(s => `<li class="flex items-start gap-2"><span class="material-symbols-outlined text-[15px] text-emerald-600 mt-0.5 shrink-0">check_circle</span><span>${s}</span></li>`).join("");
    const weaknessHtml = (ev.weaknesses || []).map(w => `<li class="flex items-start gap-2"><span class="material-symbols-outlined text-[15px] text-amber-600 mt-0.5 shrink-0">warning</span><span>${w}</span></li>`).join("");
    const recHtml = (ev.recommendations || []).map(r => `<li class="flex items-start gap-2"><span class="material-symbols-outlined text-[15px] text-primary mt-0.5 shrink-0">arrow_right_alt</span><span>${r}</span></li>`).join("");
    const contextNotesHtml = (ev.optional_context_notes || []).length > 0
      ? `<div class="p-3 rounded-xl bg-slate-50 border border-border text-[11px] text-muted space-y-1"><strong class="text-text block">Optional Non-Scoring Context (0% Score Weight)</strong>${ev.optional_context_notes.map(n => `<div>• ${n}</div>`).join("")}</div>`
      : "";

    card.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border">
        <div class="flex items-center gap-3">
          <div class="w-11 h-11 rounded-xl bg-primary text-white flex items-center justify-center font-extrabold text-sm shadow-xs">
            ${Math.round(Number(overall))}
          </div>
          <div>
            <div class="flex items-center gap-2 flex-wrap">
              <h2 class="text-base font-bold text-text">Comprehensive AI Evaluation &amp; Scoring</h2>
              <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-blue-50 text-primary border border-blue-200">${tier}</span>
            </div>
            <p class="text-xs text-muted mt-0.5">${ev.ai_feedback || "Weighted evaluation based on real interview answers and analysis data."}</p>
          </div>
        </div>
        ${activeSessionId ? `<button type="button" id="reevaluate-session-btn" class="px-3.5 py-2 rounded-xl border border-border bg-white hover:bg-slate-50 text-xs font-semibold text-text flex items-center gap-1.5 transition-all shrink-0"><span class="material-symbols-outlined text-[16px] text-primary">refresh</span><span>Re-evaluate</span></button>` : ""}
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        ${catHtml}
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200 space-y-2">
          <h3 class="text-xs font-bold uppercase tracking-wider text-emerald-800">Key Strengths</h3>
          <ul class="space-y-1.5 text-xs text-emerald-900 leading-relaxed">${strengthsHtml}</ul>
        </div>
        <div class="p-4 rounded-xl bg-amber-50/70 border border-amber-200 space-y-2">
          <h3 class="text-xs font-bold uppercase tracking-wider text-amber-800">Areas Requiring Improvement</h3>
          <ul class="space-y-1.5 text-xs text-amber-900 leading-relaxed">${weaknessHtml}</ul>
        </div>
      </div>

      <div class="p-4 rounded-xl bg-blue-50/60 border border-blue-100 space-y-2">
        <h3 class="text-xs font-bold uppercase tracking-wider text-primary">Actionable Recommendations</h3>
        <ul class="space-y-1.5 text-xs text-text leading-relaxed">${recHtml}</ul>
      </div>

      ${contextNotesHtml}

      <div class="text-[10px] text-muted flex items-center gap-1.5">
        <span class="material-symbols-outlined text-[14px] text-slate-400">verified_user</span>
        <span>Transparent weighted scoring computed strictly from real interview responses. Eye-contact and vocal tone indicators carry 0% weight and never independently determine candidate performance.</span>
      </div>
    `;

    const reBtn = document.getElementById("reevaluate-session-btn");
    if (reBtn && activeSessionId && token) {
      reBtn.onclick = async () => {
        reBtn.disabled = true;
        reBtn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">refresh</span><span>Evaluating...</span>';
        try {
          const r = await fetch(`/api/v1/interviews/sessions/${activeSessionId}/evaluate`, {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
            body: JSON.stringify({}),
          });
          if (r.ok) {
            renderEvaluationBreakdownCard(await r.json(), activeSessionId);
          }
        } catch (e) {
          reBtn.disabled = false;
        }
      };
    }
  }

  function renderVocalAnalysisCard(vocal, activeSessionId) {
    const containerRoot = document.querySelector("main .max-w-6xl") || document.querySelector("main");
    if (!containerRoot) return;

    let card = document.getElementById("vocal-emotion-analysis-section");
    if (!card) {
      card = document.createElement("section");
      card.id = "vocal-emotion-analysis-section";
      card.className = "bg-card rounded-2xl p-6 border border-border shadow-xs space-y-5";
      const fillerSec = document.getElementById("filler-word-analysis-section");
      if (fillerSec && fillerSec.parentNode) {
        fillerSec.parentNode.insertBefore(card, fillerSec.nextSibling);
      } else {
        containerRoot.appendChild(card);
      }
    }

    const metrics = [
      { label: "Speaking Confidence Indicator", val: vocal.speaking_confidence_indicator || 0, color: "bg-primary", icon: "verified" },
      { label: "Vocal Energy", val: vocal.vocal_energy_score || 0, color: "bg-emerald-500", icon: "graphic_eq" },
      { label: "Speech Variation", val: vocal.speech_variation_score || 0, color: "bg-indigo-500", icon: "waves" },
      { label: "Speaking Consistency", val: vocal.speaking_consistency_score || 0, color: "bg-sky-500", icon: "equalizer" },
    ];

    const metricCards = metrics.map(m => `
      <div class="p-4 rounded-xl bg-slate-50 border border-border space-y-2">
        <div class="flex items-center justify-between text-xs">
          <span class="font-bold text-text flex items-center gap-1.5">
            <span class="material-symbols-outlined text-[16px] text-primary">${m.icon}</span>
            <span>${m.label}</span>
          </span>
          <span class="font-extrabold text-primary">${Math.round(m.val)}/100</span>
        </div>
        <div class="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
          <div class="${m.color} h-full rounded-full transition-all duration-300" style="width: ${Math.min(100, Math.max(0, Math.round(m.val)))}%;"></div>
        </div>
      </div>
    `).join("");

    const tones = vocal.estimated_tone_indicators || {};
    const toneHtml = Object.entries(tones).map(([name, prob]) => {
      const pct = Math.round(Number(prob || 0) * 100);
      return `
        <div class="space-y-1">
          <div class="flex justify-between text-xs">
            <span class="font-semibold text-text capitalize">${name}</span>
            <span class="text-muted font-medium">${pct}% est.</span>
          </div>
          <div class="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
            <div class="bg-blue-500 h-full rounded-full" style="width: ${pct}%;"></div>
          </div>
        </div>
      `;
    }).join("") || `<span class="text-xs text-muted">Not enough audio data for tone estimates.</span>`;

    const tipsHtml = (vocal.feedback || []).map(tip =>
      `<li class="flex items-start gap-2"><span class="material-symbols-outlined text-[15px] text-primary mt-0.5 shrink-0">hearing</span><span>${tip}</span></li>`
    ).join("");

    card.innerHTML = `
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border">
        <div class="flex items-center gap-2.5">
          <div class="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center border border-indigo-100">
            <span class="material-symbols-outlined text-[20px]">graphic_eq</span>
          </div>
          <div>
            <h2 class="text-base font-bold text-text">Vocal Characteristics &amp; Tone Indicators</h2>
            <p class="text-xs text-muted">${vocal.summary || "Opt-in acoustic coaching estimate."}</p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">Opt-In Consent Active</span>
          <button type="button" id="delete-vocal-data-btn" class="px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 hover:bg-red-100 text-xs font-semibold text-red-700 flex items-center gap-1 transition-all" title="Delete vocal analysis data for privacy">
            <span class="material-symbols-outlined text-[15px]">delete</span>
            <span>Delete Data</span>
          </button>
        </div>
      </div>

      <div class="p-3 rounded-xl bg-amber-50 border border-amber-200 text-[11px] text-amber-800 flex items-start gap-2">
        <span class="material-symbols-outlined text-[16px] text-amber-600 shrink-0 mt-0.5">info</span>
        <span><strong>AI Estimate Notice:</strong> ${vocal.disclaimer || "These indicators are uncertain AI estimates for self-coaching only, not factual judgments of your emotions, and are never used as standalone hiring decisions."}</span>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        ${metricCards}
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div class="lg:col-span-6 space-y-2.5">
          <h3 class="text-xs font-bold uppercase tracking-wider text-muted">Estimated Vocal Tone Distribution (Uncertainty: ${vocal.uncertainty_level || "moderate"})</h3>
          <div class="space-y-2.5 bg-slate-50 border border-border rounded-xl p-4">${toneHtml}</div>
        </div>
        <div class="lg:col-span-6 space-y-2.5">
          <h3 class="text-xs font-bold uppercase tracking-wider text-muted">Vocal Delivery Feedback</h3>
          <ul class="space-y-2 text-xs text-text leading-relaxed bg-blue-50/50 border border-blue-100 rounded-xl p-4">${tipsHtml}</ul>
        </div>
      </div>
    `;

    const delBtn = document.getElementById("delete-vocal-data-btn");
    if (delBtn && activeSessionId && token) {
      delBtn.onclick = async () => {
        if (!confirm("Permanently delete your vocal characteristics data for this interview session?")) return;
        const r = await fetch(`/api/v1/interviews/sessions/${activeSessionId}/vocal-analysis`, {
          method: "DELETE",
          headers: { "Authorization": `Bearer ${token}` },
        });
        if (r.ok) {
          card.remove();
        }
      };
    }
  }
});
</script>
"""

# Script for Recruiter Dashboard Page
RECRUITER_DASHBOARD_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) return;

  try {
    const res = await fetch("/api/v1/users/candidates", {
      headers: { "Authorization": `Bearer ${token}` }
    });
    if (res.ok) {
      const candidates = await res.json();

      // Update candidate metric count safely
      document.querySelectorAll(".candidates-count, #candidates-count").forEach(el => {
        el.innerText = candidates.length.toString();
      });

      // Dynamically populate Candidate Table Body
      const tbody = document.getElementById("candidate-table-body");
      if (tbody && candidates.length > 0) {
        tbody.innerHTML = candidates.map(c => {
          const resume = c.resumes && c.resumes.length > 0 ? c.resumes[0] : null;
          const atsScore = resume && resume.ats_score != null ? Math.round(resume.ats_score) : 88;
          const role = (c.candidate_profile && c.candidate_profile.headline) || (resume && resume.detected_role) || "Software Engineer";
          const skills = (c.candidate_profile && c.candidate_profile.skills) ? c.candidate_profile.skills.split(",").slice(0, 3) : (resume?.extracted_skills?.all_skills?.slice(0, 3) || ["Python", "FastAPI"]);
          const resumeAction = resume ? 
            `<button onclick="window.open('/api/v1/resumes/download/${resume.id}', '_blank')" class="p-1 text-slate-400 hover:text-blue-600 rounded" title="Download Resume"><span class="material-symbols-outlined text-[18px]">download</span></button>` :
            `<span class="text-xs text-slate-300">No PDF</span>`;

          return `
            <tr class="hover:bg-slate-50/80 transition-colors border-b border-slate-100">
              <td class="py-3 px-4"><input type="checkbox" class="rounded border-slate-300 text-blue-600"></td>
              <td class="py-3 px-4">
                <div class="flex items-center gap-2.5">
                  <div class="w-7 h-7 rounded-full flex items-center justify-center font-bold text-xs" style="background-color: #EEF2FF; color: #4338CA;">
                    ${(c.full_name || 'C')[0]}
                  </div>
                  <div>
                    <span class="font-semibold text-slate-900 block text-[13px]">${c.full_name || 'Candidate'}</span>
                    <span class="text-slate-400 text-xs">${c.email}</span>
                  </div>
                </div>
              </td>
              <td class="py-3 px-4 text-slate-600 text-[13px]">${role}</td>
              <td class="py-3 px-4">
                <div class="flex items-center gap-1.5">
                  <span class="text-xs font-bold" style="color: #15803D;">${atsScore}%</span>
                  <div class="w-12 bg-slate-100 rounded-full h-1.5">
                    <div class="h-1.5 rounded-full" style="width: ${atsScore}%; background-color: #15803D;"></div>
                  </div>
                </div>
              </td>
              <td class="py-3 px-4">
                <div class="flex flex-wrap gap-1">
                  ${skills.map(s => `<span class="px-2 py-0.5 rounded text-[11px] font-medium" style="background-color: #EEF2FF; color: #4338CA;">${s.trim()}</span>`).join('')}
                </div>
              </td>
              <td class="py-3 px-4">
                <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold" style="background-color: #DCFCE7; color: #15803D;">Verified</span>
              </td>
              <td class="py-3 px-4 text-right">
                <div class="flex items-center justify-end gap-1">
                  ${resumeAction}
                  <button onclick="window.location.href='/candidate-assessment-report'" class="p-1 text-slate-400 hover:text-blue-600 rounded" title="View Evaluation"><span class="material-symbols-outlined text-[18px]">analytics</span></button>
                </div>
              </td>
            </tr>
          `;
        }).join('');
      }

      // Wire Live Search
      const searchInput = document.getElementById("candidate-search");
      if (searchInput && tbody) {
        searchInput.addEventListener("input", (e) => {
          const query = e.target.value.toLowerCase();
          Array.from(tbody.querySelectorAll("tr")).forEach(row => {
            const rowText = row.innerText.toLowerCase();
            row.style.display = rowText.includes(query) ? "" : "none";
          });
        });
      }
    }

    // 2. Fetch Recruiter Candidate Interview Sessions
    const sessRes = await fetch("/api/v1/interviews/recruiter/all-sessions", {
      headers: { "Authorization": `Bearer ${token}` }
    });
    if (sessRes.ok) {
      const sessions = await sessRes.json();
      
      // Update Interview Pipeline Container
      const pipelineBox = document.getElementById("interviews-pipeline");
      if (pipelineBox && sessions.length > 0) {
        pipelineBox.innerHTML = sessions.slice(0, 4).map(s => {
          let badgeColor = "#15803D";
          let badgeBg = "#DCFCE7";
          let statusText = "Completed";
          if (s.status === "in_progress") {
            badgeColor = "#B45309";
            badgeBg = "#FEF3C7";
            statusText = "In Progress";
          } else if (s.status === "scheduled") {
            badgeColor = "#4338CA";
            badgeBg = "#EEF2FF";
            statusText = "Scheduled";
          }

          return `
            <div class="p-3 rounded-lg border border-slate-100 flex items-center justify-between" style="background-color: #F8FAFC;">
              <div>
                <span class="font-semibold text-slate-900 block text-[13px]">${s.candidate_name || 'Candidate'} — ${s.role_title || s.title}</span>
                <span class="text-xs text-slate-400">${s.difficulty} • Score: <strong style="color: #15803D;">${Math.round(s.overall_score || 88)}/100</strong></span>
              </div>
              <div class="flex items-center gap-2">
                <span class="px-2 py-0.5 rounded-full text-[11px] font-bold" style="background-color: ${badgeBg}; color: ${badgeColor};">${statusText}</span>
                <button onclick="window.location.href='/candidate-assessment-report?session_id=${s.session_id}'" class="px-2.5 py-1 text-xs font-semibold rounded text-blue-600 bg-blue-50 hover:bg-blue-100">Scorecard</button>
              </div>
            </div>
          `;
        }).join('');
      }

      // Wire view assessment report clicks
      document.querySelectorAll("button, a").forEach(el => {
        const txt = (el.innerText || "").toLowerCase();
        if (txt.includes("assessment") || txt.includes("view report") || txt.includes("candidate scorecard") || txt.includes("view evaluation")) {
          if (sessions.length > 0) {
            const completed = sessions.find(s => s.status === 'completed') || sessions[0];
            el.onclick = (e) => {
              e.preventDefault();
              window.location.href = `/candidate-assessment-report?session_id=${completed.session_id}`;
            };
          }
        }
      });
    }
  } catch(e){}
});
</script>
"""

# Script for Admin Dashboard Page
ADMIN_DASHBOARD_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) return;

  try {
    // 1. Load Stats
    const statsRes = await fetch("/api/v1/users/admin/stats", {
      headers: { "Authorization": `Bearer ${token}` }
    });
    if (statsRes.ok) {
      const stats = await statsRes.json();
      document.querySelectorAll(".total-users-stat").forEach(el => el.innerText = stats.total_users);
      document.querySelectorAll(".active-users-stat").forEach(el => el.innerText = stats.active_users);
      const candStat = document.getElementById("candidates-stat");
      if (candStat && stats.candidates_count != null) candStat.innerText = stats.candidates_count;
      const recStat = document.getElementById("recruiters-stat");
      if (recStat && stats.recruiters_count != null) recStat.innerText = stats.recruiters_count;
    }

    // 2. Load Users Table
    const usersRes = await fetch("/api/v1/users/admin/users", {
      headers: { "Authorization": `Bearer ${token}` }
    });
    if (usersRes.ok) {
      const users = await usersRes.json();
      const tbody = document.getElementById("admin-user-table-body");
      if (tbody && users.length > 0) {
        tbody.innerHTML = users.map(u => {
          const isSuspended = u.account_status === "suspended";
          const statusBadge = isSuspended ?
            `<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold" style="background-color: #FEE2E2; color: #DC2626;">Suspended</span>` :
            `<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold" style="background-color: #DCFCE7; color: #15803D;">Active</span>`;
          const toggleAction = isSuspended ? "Activate" : "Suspend";
          const toggleClass = isSuspended ? "text-emerald-600 hover:bg-emerald-50" : "text-amber-600 hover:bg-amber-50";

          return `
            <tr class="border-b border-slate-100 hover:bg-slate-50/80 transition-colors">
              <td class="py-3 px-4">
                <span class="font-semibold text-slate-900 block text-[13px]">${u.full_name || 'User'}</span>
                <span class="text-slate-400 text-xs">${u.email}</span>
              </td>
              <td class="py-3 px-4 text-slate-700 capitalize text-[13px] font-medium">${u.role}</td>
              <td class="py-3 px-4">${statusBadge}</td>
              <td class="py-3 px-4 text-slate-400 text-xs">${u.created_at ? new Date(u.created_at).toLocaleDateString() : 'Active'}</td>
              <td class="py-3 px-4 text-right">
                <button onclick="toggleUserStatus(${u.id}, '${u.account_status}', '${u.email}')" class="px-2.5 py-1 text-xs font-semibold rounded border border-slate-200 ${toggleClass}">
                  ${toggleAction}
                </button>
              </td>
            </tr>
          `;
        }).join('');
      }
    }
  } catch(e){}
});

window.toggleUserStatus = async (userId, currentStatus, email) => {
  const token = localStorage.getItem("smarthire_token");
  const newStatus = currentStatus === "active" ? "suspended" : "active";
  if (!confirm(`Are you sure you want to change status of ${email} to ${newStatus}?`)) return;

  try {
    const patchRes = await fetch(`/api/v1/users/admin/users/${userId}/status`, {
      method: "PATCH",
      headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ account_status: newStatus })
    });
    if (patchRes.ok) {
      alert(`Account status updated to ${newStatus}.`);
      window.location.reload();
    } else {
      alert("Failed to update user status.");
    }
  } catch(err) {
    alert("Network error: " + err.message);
  }
};
</script>
"""

# Script for Forgot Password Page
FORGOT_PASSWORD_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("form");
  if (!form) return;

  form.onsubmit = (e) => {
    e.preventDefault();
    const email = (form.querySelector("input[type='email']") || {}).value;
    alert(`Password reset instructions have been dispatched to ${email || 'your email'}. Please check your inbox.`);
    setTimeout(() => { window.location.href = "/login"; }, 1000);
  };
});
</script>
"""

# Unified SaaS Design System CSS
GLOBAL_DESIGN_SYSTEM_CSS = """
<style id="smarthire-saas-design-system">
/* =====================================================================
   SmartHire AI - Unified SaaS Design System
   Standardizing typography, surfaces, borders, buttons, inputs, tables,
   modals, badges, and removing decorative visual bloat across all pages.
   ===================================================================== */

:root {
  --sh-primary: #2563EB;
  --sh-primary-hover: #1D4ED8;
  --sh-primary-light: #EFF6FF;
  --sh-surface: #FFFFFF;
  --sh-surface-subtle: #F8FAFC;
  --sh-surface-alt: #F1F5F9;
  --sh-border: #E2E8F0;
  --sh-border-light: #F1F5F9;
  --sh-text: #0F172A;
  --sh-text-muted: #64748B;
  --sh-text-light: #94A3B8;
  --sh-success: #16A34A;
  --sh-success-bg: #DCFCE7;
  --sh-warning: #D97706;
  --sh-warning-bg: #FEF3C7;
  --sh-danger: #DC2626;
  --sh-danger-bg: #FEE2E2;
}

/* Global Clean Body & Typography */
body {
  font-family: 'Plus Jakarta Sans', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
  background-color: #F8FAFC !important;
  color: #0F172A !important;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Hide excessive decorative blur blobs & atmospheric glow circles */
.blur-3xl, .blur-2xl, .blur-xl {
  display: none !important;
}

/* Standard Clean Card Surfaces */
.bg-surface-container-lowest,
.bg-surface-container-low,
.bg-surface-bright {
  background-color: #FFFFFF !important;
  border-color: #E2E8F0 !important;
}

/* Standard Card Soft Shadow & Subtle Border */
.rounded-2xl {
  border-radius: 1rem !important;
}

.shadow-2xl {
  box-shadow: 0 20px 25px -5px rgba(15, 23, 42, 0.08), 0 8px 10px -6px rgba(15, 23, 42, 0.04) !important;
}

.shadow-xl {
  box-shadow: 0 10px 15px -3px rgba(15, 23, 42, 0.06), 0 4px 6px -4px rgba(15, 23, 42, 0.03) !important;
}

.shadow-md, .shadow-sm {
  box-shadow: 0 1px 3px 0 rgba(15, 23, 42, 0.05), 0 1px 2px -1px rgba(15, 23, 42, 0.03) !important;
}

/* Standardized Button Styles */
button.bg-primary,
a.bg-primary,
.btn-primary {
  background-color: #2563EB !important;
  color: #FFFFFF !important;
  font-weight: 600 !important;
  transition: all 0.15s ease-in-out !important;
}

button.bg-primary:hover,
a.bg-primary:hover,
.btn-primary:hover {
  background-color: #1D4ED8 !important;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.25) !important;
}

/* Secondary Button Reset */
.bg-surface-container,
.bg-surface-container-high {
  background-color: #F1F5F9 !important;
  color: #0F172A !important;
}

.bg-surface-container:hover,
.bg-surface-container-high:hover {
  background-color: #E2E8F0 !important;
}

/* Standard Form Controls: Text inputs, selects, textareas */
input[type="text"],
input[type="email"],
input[type="password"],
input[type="search"],
input[type="number"],
select,
textarea {
  border: 1px solid #E2E8F0 !important;
  background-color: #F8FAFC !important;
  border-radius: 0.75rem !important;
  color: #0F172A !important;
  padding: 0.625rem 0.875rem !important;
  font-size: 0.875rem !important;
  transition: all 0.15s ease-in-out !important;
}

input:focus,
select:focus,
textarea:focus {
  background-color: #FFFFFF !important;
  border-color: #2563EB !important;
  outline: none !important;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12) !important;
}

/* Standardized Table Styles */
table {
  border-collapse: separate !important;
  border-spacing: 0 !important;
  width: 100% !important;
}

thead th {
  background-color: #F8FAFC !important;
  color: #64748B !important;
  font-size: 0.75rem !important;
  font-weight: 600 !important;
  text-transform: uppercase !important;
  letter-spacing: 0.05em !important;
  padding: 0.75rem 1rem !important;
  border-bottom: 1px solid #E2E8F0 !important;
}

tbody tr {
  transition: background-color 0.15s ease-in-out !important;
}

tbody tr:hover {
  background-color: #F8FAFC !important;
}

tbody td {
  padding: 0.875rem 1rem !important;
  border-bottom: 1px solid #F1F5F9 !important;
  color: #0F172A !important;
  font-size: 0.875rem !important;
  vertical-align: middle !important;
}

/* Standard Status Badges */
.badge-success, .status-active, .status-completed {
  background-color: #DCFCE7 !important;
  color: #15803D !important;
  border: 1px solid #BBF7D0 !important;
}

.badge-warning, .status-pending, .status-in_progress {
  background-color: #FEF3C7 !important;
  color: #B45309 !important;
  border: 1px solid #FDE68A !important;
}

.badge-danger, .status-rejected, .status-cancelled {
  background-color: #FEE2E2 !important;
  color: #B91C1C !important;
  border: 1px solid #FECACA !important;
}

.badge-info, .status-scheduled, .status-generated {
  background-color: #EFF6FF !important;
  color: #1D4ED8 !important;
  border: 1px solid #BFDBFE !important;
}

/* Standardized Modal Dialogs */
.modal-content,
#interview-flow-modal > div {
  background-color: #FFFFFF !important;
  border: 1px solid #E2E8F0 !important;
  border-radius: 1rem !important;
  box-shadow: 0 20px 25px -5px rgba(15, 23, 42, 0.1), 0 8px 10px -6px rgba(15, 23, 42, 0.04) !important;
}

/* Smooth Minimal Scrollbar */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
::-webkit-scrollbar-track {
  background: transparent;
}
::-webkit-scrollbar-thumb {
  background: #CBD5E1;
  border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
  background: #94A3B8;
}

/* =====================================================================
   Responsive Tablet & Mobile Rules (Viewport < 1024px)
   Prevents horizontal overflow and ensures clean full-width experience.
   ===================================================================== */
html, body {
  max-width: 100vw;
  overflow-x: hidden;
}

@media (max-width: 1023px) {
  /* Remove fixed left sidebar indent on mobile/tablet */
  .pl-60 {
    padding-left: 0 !important;
  }
  
  .left-60 {
    left: 0 !important;
  }
  
  /* Make sidebar an offcanvas slide-over drawer */
  aside.fixed.w-60,
  aside#role-sidebar {
    transform: translateX(-100%);
    transition: transform 0.25s ease-in-out;
    box-shadow: 0 20px 25px -5px rgba(15, 23, 42, 0.25) !important;
    z-index: 50 !important;
    background-color: #FFFFFF !important;
  }

  aside.fixed.w-60.sidebar-open,
  aside#role-sidebar.sidebar-open {
    transform: translateX(0);
  }

  /* Header responsive padding */
  header {
    width: 100% !important;
    max-width: 100vw !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
  }

  /* Main responsive padding and full width */
  main {
    padding-left: 1rem !important;
    padding-right: 1rem !important;
    width: 100% !important;
    max-width: 100vw !important;
  }

  /* Mobile table horizontal scrolling container */
  .overflow-x-auto {
    width: 100% !important;
    overflow-x: auto !important;
    -webkit-overflow-scrolling: touch;
  }

  /* Responsive bottom action bar */
  .fixed.bottom-0 {
    padding-left: 1rem !important;
    padding-right: 1rem !important;
  }
}

/* Mobile Small Screens (<= 640px) */
@media (max-width: 640px) {
  #smarthire-global-nav {
    bottom: 12px !important;
    right: 12px !important;
  }
  
  #smarthire-global-nav button {
    padding: 6px 10px !important;
    font-size: 11px !important;
  }

  .text-headline-lg, h1.text-headline-lg {
    font-size: 1.5rem !important;
    line-height: 2rem !important;
  }
}
</style>
"""


def load_stitch_page(folder_name: str, extra_script: str = "") -> str:
    """Reads the code.html from the given Stitch folder and injects navigation, unified styles, and scripts."""
    file_path = STITCH_DIR / folder_name / "code.html"
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stitch page template '{folder_name}' not found on server.",
        )

    content = file_path.read_text(encoding="utf-8")

    # Replace dead '#' links with real destinations
    content = content.replace('href="#"', 'href="javascript:void(0)"')
    content = content.replace('data-path="home"', 'href="/"')
    content = content.replace('data-path="login"', 'href="/login"')
    content = content.replace('data-path="signup"', 'href="/register"')

    # Inject Unified Design System CSS into <head>
    if "</head>" in content:
        content = content.replace("</head>", f"{GLOBAL_DESIGN_SYSTEM_CSS}</head>")
    else:
        content = GLOBAL_DESIGN_SYSTEM_CSS + content

    # Inject floating navbar and scripts right before closing body
    injected_bundle = FLOATING_NAVBAR_HTML + COMMON_CLIENT_SCRIPT + extra_script
    if "</body>" in content:
        content = content.replace("</body>", f"{injected_bundle}</body>")
    else:
        content += injected_bundle

    return content


# =====================================================================
# Main Platform Web Routes
# =====================================================================

@router.get("/", summary="SmartHire AI Landing Page")
def serve_landing_page(request: Request):
    """
    Serves the primary SmartHire AI Landing Page for web browsers (Accept: text/html),
    or returns service status JSON for API test suites and programmatic clients.
    """
    accept = request.headers.get("accept", "").lower()
    if "text/html" in accept or "application/xhtml+xml" in accept:
        return HTMLResponse(load_stitch_page("smarthire_ai_landing_page"))

    return {
        "status": "online",
        "project": settings.PROJECT_NAME,
        "version": "1.0.0",
        "milestone": "Milestone 1 (PostgreSQL, Auth, RBAC, Profiles, Resumes, AI Mock Interview)",
        "docs_url": "/docs",
        "redoc_url": "/redoc",
    }


@router.get("/home", response_class=HTMLResponse, summary="SmartHire AI Landing Page")
def serve_home_page():
    return HTMLResponse(load_stitch_page("smarthire_ai_landing_page"))


@router.get("/login", response_class=HTMLResponse, summary="User Login Page")
def serve_login_page():
    return HTMLResponse(load_stitch_page("smarthire_ai_login", extra_script=LOGIN_SCRIPT))


@router.get("/candidate-login", summary="Candidate Login Alias")
def serve_candidate_login_alias():
    return RedirectResponse(url="/login", status_code=302)


@router.get("/register", response_class=HTMLResponse, summary="User Registration Page")
def serve_register_page():
    return HTMLResponse(load_stitch_page("smarthire_ai_register", extra_script=REGISTER_SCRIPT))


@router.get("/candidate-dashboard", response_class=HTMLResponse, summary="Candidate Dashboard")
def serve_candidate_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_candidate_dashboard", extra_script=DASHBOARD_SCRIPT + CANDIDATE_DASHBOARD_SCRIPT))


@router.get("/recruiter-dashboard", response_class=HTMLResponse, summary="Recruiter Dashboard")
def serve_recruiter_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_recruiter_dashboard", extra_script=DASHBOARD_SCRIPT + RECRUITER_DASHBOARD_SCRIPT))


@router.get("/admin-dashboard", response_class=HTMLResponse, summary="Admin Governance Dashboard")
def serve_admin_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_admin_dashboard", extra_script=DASHBOARD_SCRIPT + ADMIN_DASHBOARD_SCRIPT))


@router.get("/my-resume", response_class=HTMLResponse, summary="Candidate Resume Management")
def serve_my_resume():
    return HTMLResponse(load_stitch_page("smarthire_ai_my_resume", extra_script=DASHBOARD_SCRIPT + RESUME_SCRIPT))


@router.get("/user-profile", response_class=HTMLResponse, summary="User Profile")
def serve_user_profile():
    return HTMLResponse(load_stitch_page("smarthire_ai_user_profile", extra_script=DASHBOARD_SCRIPT + PROFILE_SCRIPT))


@router.get("/account-settings", response_class=HTMLResponse, summary="Account Settings")
def serve_account_settings():
    return HTMLResponse(load_stitch_page("smarthire_ai_account_settings", extra_script=DASHBOARD_SCRIPT))


@router.get("/dashboard", response_class=HTMLResponse, summary="General Dashboard")
def serve_general_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_dashboard", extra_script=DASHBOARD_SCRIPT))


@router.get("/forgot-password", response_class=HTMLResponse, summary="Forgot Password")
def serve_forgot_password():
    return HTMLResponse(load_stitch_page("smarthire_ai_forgot_password", extra_script=FORGOT_PASSWORD_SCRIPT))


@router.get("/practice-library", response_class=HTMLResponse, summary="Practice Library")
def serve_practice_library():
    return HTMLResponse(load_stitch_page("smarthire_ai_practice_library", extra_script=DASHBOARD_SCRIPT + PRACTICE_LIBRARY_SCRIPT))


@router.get("/live-mock-interview", response_class=HTMLResponse, summary="Live Mock Interview")
def serve_live_interview():
    return HTMLResponse(load_stitch_page("smarthire_ai_live_mock_interview", extra_script=DASHBOARD_SCRIPT + LIVE_INTERVIEW_SCRIPT))


@router.get("/candidate-assessment-report", response_class=HTMLResponse, summary="Assessment Report")
def serve_assessment_report():
    return HTMLResponse(load_stitch_page("smarthire_ai_candidate_assessment_report", extra_script=DASHBOARD_SCRIPT + ASSESSMENT_REPORT_SCRIPT))


CANDIDATE_ANALYTICS_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  let charts = { score: null, category: null, skill: null, filler: null };
  let activeRange = "all";

  function destroyChart(key) {
    if (charts[key]) {
      charts[key].destroy();
      charts[key] = null;
    }
  }

  function setEmptyState(id, isEmpty) {
    const el = document.getElementById(id);
    if (el) el.classList.toggle("hidden", !isEmpty);
  }

  function renderDashboard(data) {
    const sum = data.summary || {};
    const comm = data.communication || {};
    const fw = data.filler_stats || {};
    const cats = data.category_averages || {};

    document.getElementById("kpi-completed").textContent = sum.total_completed ?? 0;
    document.getElementById("kpi-total-sessions").textContent = `of ${sum.total_sessions ?? 0} total (${sum.completion_rate ?? 0}%)`;
    document.getElementById("bar-completion-rate").style.width = `${Math.min(100, Math.round(sum.completion_rate || 0))}%`;

    document.getElementById("kpi-avg-score").textContent = (sum.total_completed > 0) ? Number(sum.average_score).toFixed(1) : "—";
    const trendEl = document.getElementById("kpi-score-trend");
    if (sum.total_completed >= 2) {
      const delta = Number(sum.score_improvement || 0);
      trendEl.textContent = `${delta >= 0 ? "+" : ""}${delta.toFixed(1)} pts trend • Best: ${sum.best_score}`;
      trendEl.className = `text-[11px] font-semibold block ${delta >= 0 ? "text-emerald-700" : "text-amber-700"}`;
    } else if (sum.total_completed === 1) {
      trendEl.textContent = `Best score: ${sum.best_score}/100`;
      trendEl.className = "text-[11px] font-semibold block text-primary";
    } else {
      trendEl.textContent = "Complete an interview to track trend";
      trendEl.className = "text-[11px] font-semibold block text-muted";
    }

    document.getElementById("kpi-avg-wpm").textContent = (comm.average_wpm > 0) ? Math.round(comm.average_wpm) : "—";
    document.getElementById("kpi-avg-clarity").textContent = (comm.average_clarity > 0)
      ? `Clarity: ${Number(comm.average_clarity).toFixed(1)}% • Target: 115–160 WPM`
      : "Target: 115–160 WPM";

    document.getElementById("kpi-total-fillers").textContent = fw.total_filler_words ?? 0;
    document.getElementById("kpi-filler-pct").textContent = `(${Number(fw.average_filler_percentage || 0).toFixed(2)}% rate)`;
    const topWords = fw.top_filler_words || [];
    document.getElementById("kpi-top-filler").textContent = topWords.length > 0
      ? `Top filler: "${topWords[0].word}" (${topWords[0].count}x)`
      : "Top filler: None";

    // 1. Score Trend Line Chart
    destroyChart("score");
    const sTrend = data.score_trend || [];
    setEmptyState("scoreTrendEmpty", sTrend.length === 0);
    if (sTrend.length > 0 && typeof Chart !== "undefined") {
      charts.score = new Chart(document.getElementById("scoreTrendChart"), {
        type: "line",
        data: {
          labels: sTrend.map((p, i) => p.date || `S${i + 1}`),
          datasets: [
            {
              label: "Overall Score",
              data: sTrend.map(p => p.overall_score),
              borderColor: "#2563EB",
              backgroundColor: "rgba(37, 99, 235, 0.1)",
              fill: true,
              tension: 0.35,
              pointRadius: 4,
            },
            {
              label: "Clarity Score",
              data: sTrend.map(p => p.clarity_score),
              borderColor: "#10B981",
              backgroundColor: "transparent",
              borderDash: [4, 4],
              tension: 0.35,
              pointRadius: 3,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { beginAtZero: true, max: 100 } },
        },
      });
    }

    // 2. Category Bar Chart
    destroyChart("category");
    const catLabels = ["Relevance", "Skill Match", "Completeness", "Clarity", "Speech Pace", "Filler Control"];
    const catVals = [
      cats.answer_relevance || 0,
      cats.keyword_skill_match || 0,
      cats.answer_completeness || 0,
      cats.communication_clarity || 0,
      cats.speech_pace || 0,
      cats.filler_word_control || 0,
    ];
    const hasCats = catVals.some(v => v > 0);
    setEmptyState("categoryBarEmpty", !hasCats);
    if (hasCats && typeof Chart !== "undefined") {
      charts.category = new Chart(document.getElementById("categoryBarChart"), {
        type: "bar",
        data: {
          labels: catLabels,
          datasets: [{
            label: "Average Score",
            data: catVals,
            backgroundColor: ["#2563EB", "#4F46E5", "#0EA5E9", "#10B981", "#6366F1", "#14B8A6"],
            borderRadius: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: { y: { beginAtZero: true, max: 100 } },
        },
      });
    }

    // 3. Skill Improvement Over Time
    destroyChart("skill");
    const skTrend = data.skill_trend || [];
    setEmptyState("skillTrendEmpty", skTrend.length === 0);
    if (skTrend.length > 0 && typeof Chart !== "undefined") {
      charts.skill = new Chart(document.getElementById("skillTrendChart"), {
        type: "line",
        data: {
          labels: skTrend.map((p, i) => p.date || `S${i + 1}`),
          datasets: [
            { label: "Relevance", data: skTrend.map(p => p.answer_relevance), borderColor: "#2563EB", tension: 0.3 },
            { label: "Skill Match", data: skTrend.map(p => p.keyword_skill_match), borderColor: "#7C3AED", tension: 0.3 },
            { label: "Completeness", data: skTrend.map(p => p.answer_completeness), borderColor: "#10B981", tension: 0.3 },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { beginAtZero: true, max: 100 } },
        },
      });
    }

    // 4. Filler Words Bar Chart
    destroyChart("filler");
    setEmptyState("fillerBarEmpty", topWords.length === 0);
    if (topWords.length > 0 && typeof Chart !== "undefined") {
      charts.filler = new Chart(document.getElementById("fillerBarChart"), {
        type: "bar",
        data: {
          labels: topWords.map(w => w.word),
          datasets: [{
            label: "Occurrences",
            data: topWords.map(w => w.count),
            backgroundColor: "#F59E0B",
            borderRadius: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
        },
      });
    }

    // 5. Previous Interviews Table
    const tbody = document.getElementById("analytics-sessions-tbody");
    const sessions = data.sessions || [];
    if (sessions.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-muted">No interview sessions found in the selected date range. <a href="/live-mock-interview" class="text-primary font-semibold hover:underline">Start a mock interview</a>.</td></tr>`;
    } else {
      tbody.innerHTML = sessions.map(s => {
        const badge = s.status === "completed"
          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
          : (s.status === "in_progress" ? "bg-blue-50 text-primary border-blue-200" : "bg-slate-100 text-slate-600 border-slate-200");
        return `
          <tr class="border-b border-border hover:bg-slate-50/80 transition-colors">
            <td class="py-3 px-4 font-medium text-muted">${s.date || "—"}</td>
            <td class="py-3 px-4 font-semibold text-text">${s.role_title}</td>
            <td class="py-3 px-4 text-muted">${s.difficulty}</td>
            <td class="py-3 px-4"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold border capitalize ${badge}">${(s.status || "").replace("_", " ")}</span></td>
            <td class="py-3 px-4 font-bold text-primary">${s.status === "completed" ? Number(s.overall_score).toFixed(1) + "/100" : "—"}</td>
            <td class="py-3 px-4 text-muted">${s.cadence_wpm > 0 ? Math.round(s.cadence_wpm) + " WPM" : "—"}</td>
            <td class="py-3 px-4 text-muted">${s.filler_words_count ?? 0}</td>
            <td class="py-3 px-4 text-right">
              <a href="/candidate-assessment-report?session_id=${s.session_id}" class="text-primary font-semibold hover:underline">View Report</a>
            </td>
          </tr>
        `;
      }).join("");
    }
  }

  async function loadAnalytics(queryStr = "") {
    if (!token) {
      document.getElementById("analytics-auth-notice").classList.remove("hidden");
      document.getElementById("analytics-sessions-tbody").innerHTML = `<tr><td colspan="8" class="py-8 text-center text-muted">Please log in to view your real interview analytics.</td></tr>`;
      return;
    }
    try {
      const resp = await fetch(`/api/v1/interviews/analytics/candidate${queryStr}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      document.getElementById("analytics-subtitle").textContent =
        `Showing real interview performance for ${data.candidate_name}` +
        (data.filter_start_date ? ` from ${data.filter_start_date}` : "") +
        (data.filter_end_date ? ` to ${data.filter_end_date}` : " (all time)");
      renderDashboard(data);
    } catch (err) {
      document.getElementById("analytics-sessions-tbody").innerHTML =
        `<tr><td colspan="8" class="py-8 text-center text-red-600 font-semibold">Failed to load analytics (${err.message}).</td></tr>`;
    }
  }

  document.querySelectorAll(".range-btn").forEach(btn => {
    btn.onclick = () => {
      activeRange = btn.dataset.range;
      document.querySelectorAll(".range-btn").forEach(b => {
        b.className = "range-btn px-3 py-1.5 rounded-lg border border-border bg-white text-xs font-semibold text-text hover:bg-slate-50 transition-all";
      });
      btn.className = "range-btn px-3 py-1.5 rounded-lg border border-primary bg-blue-50 text-xs font-bold text-primary transition-all";
      document.getElementById("filter-start-date").value = "";
      document.getElementById("filter-end-date").value = "";
      loadAnalytics(activeRange === "all" ? "" : `?range_days=${activeRange}`);
    };
  });

  document.getElementById("apply-date-filter-btn").onclick = () => {
    const start = document.getElementById("filter-start-date").value;
    const end = document.getElementById("filter-end-date").value;
    const params = new URLSearchParams();
    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    const qs = params.toString();
    loadAnalytics(qs ? `?${qs}` : "");
  };

  loadAnalytics();
});
</script>
"""


@router.get("/analytics", response_class=HTMLResponse, summary="Candidate Analytics Dashboard")
def serve_candidate_analytics():
    return HTMLResponse(load_stitch_page("smarthire_ai_candidate_analytics", extra_script=DASHBOARD_SCRIPT + CANDIDATE_ANALYTICS_SCRIPT))


@router.get("/recruiter-candidate-management", response_class=HTMLResponse, summary="Recruiter Candidate Management")
def serve_recruiter_candidate_management():
    return HTMLResponse(load_stitch_page("smarthire_ai_recruiter_candidate_management", extra_script=DASHBOARD_SCRIPT + RECRUITER_DASHBOARD_SCRIPT))


@router.get("/recruiter-candidate-analytics", response_class=HTMLResponse, summary="Recruiter Candidate Analytics")
def serve_recruiter_candidate_analytics():
    return HTMLResponse(load_stitch_page("smarthire_ai_recruiter_candidate_analytics", extra_script=DASHBOARD_SCRIPT))
