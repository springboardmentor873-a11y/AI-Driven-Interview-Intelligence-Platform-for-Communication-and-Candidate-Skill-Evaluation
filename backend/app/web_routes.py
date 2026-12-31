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
      if (type === "report_generated") return "picture_as_pdf";
      if (type === "performance_improvement") return "trending_up";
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
  const fileInput = document.getElementById("resume-file-input");
  const dropZone = document.getElementById("drop-zone");
  const replaceFileInput = document.getElementById("replace-file-input");
  const progressBox = document.getElementById("realtime-upload-progress");
  const errorBanner = document.getElementById("resume-error-banner");
  const errorText = document.getElementById("resume-error-text");
  const errorClose = document.getElementById("resume-error-close");

  const analysisBody = document.getElementById("resume-analysis-body");
  const activeSubtitle = document.getElementById("active-resume-subtitle");
  const parsingBadge = document.getElementById("parsing-status-badge");
  const reanalyzeBtn = document.getElementById("btn-reanalyze-resume");

  const sectionsCard = document.getElementById("resume-sections-card");
  const sectionsFilename = document.getElementById("resume-sections-filename");
  const sectionsBody = document.getElementById("resume-sections-body");

  const skillsBody = document.getElementById("extracted-skills-body");
  const skillsPill = document.getElementById("skills-status-pill");

  const tableBody = document.getElementById("resume-table-body");
  const countBadge = document.getElementById("resume-count-badge");

  let targetReplaceId = null;
  let allResumes = [];
  let selectedResumeId = null;

  function escapeHtml(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showError(message) {
    if (!errorBanner || !errorText) return;
    errorText.textContent = message || "An unexpected error occurred while processing the resume.";
    errorBanner.classList.remove("hidden");
  }

  function clearError() {
    if (errorBanner) errorBanner.classList.add("hidden");
  }

  if (errorClose) errorClose.addEventListener("click", clearError);

  function showProgress(fileName, fileSize, percent, statusText) {
    if (!progressBox) return;
    progressBox.style.display = "block";
    const sizeKb = fileSize ? (fileSize / 1024).toFixed(1) + " KB • " : "";
    progressBox.innerHTML = `
      <div class="p-4 rounded-xl bg-blue-50/70 border border-blue-200 space-y-2">
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="w-5 h-5 border-2 border-primary border-t-transparent rounded-full animate-spin shrink-0"></span>
            <div class="min-w-0">
              <div class="text-xs font-bold text-text truncate">${escapeHtml(fileName)}</div>
              <div class="text-[11px] text-primary font-medium">${sizeKb}${escapeHtml(statusText)}</div>
            </div>
          </div>
          <span class="text-xs font-bold text-primary shrink-0">${percent}%</span>
        </div>
        <div class="w-full h-2 rounded-full bg-blue-100 overflow-hidden">
          <div class="h-full bg-primary rounded-full transition-all duration-300" style="width:${percent}%;"></div>
        </div>
      </div>
    `;
  }

  function hideProgress() {
    if (progressBox) progressBox.style.display = "none";
  }

  function formatSize(bytes) {
    if (!bytes) return "0 KB";
    if (bytes >= 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    return (bytes / 1024).toFixed(1) + " KB";
  }

  function getSkillsObj(resume) {
    // Backend ResumeResponse uses `skills`; keep fallback for older cached shapes
    const s = resume && (resume.skills || resume.extracted_skills);
    if (!s || typeof s !== "object") {
      return {
        programming_languages: [],
        frontend_technologies: [],
        backend_technologies: [],
        databases: [],
        ai_ml: [],
        tools_and_platforms: [],
        frameworks_and_tools: [],
        technical_skills: [],
        soft_skills: [],
        all_skills: [],
        primary_domain: null,
        strongest_skills: [],
        experience_level: null,
        project_skills: [],
        skills_to_improve: [],
      };
    }
    return {
      programming_languages: Array.isArray(s.programming_languages) ? s.programming_languages : [],
      frontend_technologies: Array.isArray(s.frontend_technologies) ? s.frontend_technologies : [],
      backend_technologies: Array.isArray(s.backend_technologies) ? s.backend_technologies : [],
      databases: Array.isArray(s.databases) ? s.databases : [],
      ai_ml: Array.isArray(s.ai_ml) ? s.ai_ml : [],
      tools_and_platforms: Array.isArray(s.tools_and_platforms) ? s.tools_and_platforms : [],
      frameworks_and_tools: Array.isArray(s.frameworks_and_tools) ? s.frameworks_and_tools : [],
      technical_skills: Array.isArray(s.technical_skills) ? s.technical_skills : [],
      soft_skills: Array.isArray(s.soft_skills) ? s.soft_skills : [],
      all_skills: Array.isArray(s.all_skills) ? s.all_skills : [],
      primary_domain: s.primary_domain || resume.detected_role || null,
      strongest_skills: Array.isArray(s.strongest_skills) ? s.strongest_skills : [],
      experience_level: s.experience_level || null,
      project_skills: Array.isArray(s.project_skills) ? s.project_skills : [],
      skills_to_improve: Array.isArray(s.skills_to_improve) ? s.skills_to_improve : [],
    };
  }

  function atsColorClass(score) {
    if (score >= 80) return { text: "text-emerald-700", bar: "bg-emerald-500", bg: "bg-emerald-50 border-emerald-200" };
    if (score >= 60) return { text: "text-primary", bar: "bg-primary", bg: "bg-blue-50 border-blue-200" };
    if (score > 0) return { text: "text-amber-700", bar: "bg-amber-500", bg: "bg-amber-50 border-amber-200" };
    return { text: "text-slate-500", bar: "bg-slate-300", bg: "bg-slate-50 border-slate-200" };
  }

  const SKILL_CATEGORIES = [
    { key: "programming_languages", label: "Programming Languages", cls: "bg-blue-50 text-primary border border-blue-100" },
    { key: "frontend_technologies", label: "Frontend Technologies", cls: "bg-cyan-50 text-cyan-800 border border-cyan-200" },
    { key: "backend_technologies", label: "Backend Technologies", cls: "bg-indigo-50 text-indigo-800 border border-indigo-200" },
    { key: "databases", label: "Databases", cls: "bg-amber-50 text-amber-800 border border-amber-200" },
    { key: "ai_ml", label: "AI & Machine Learning", cls: "bg-purple-50 text-purple-800 border border-purple-200" },
    { key: "tools_and_platforms", label: "Tools & Platforms", cls: "bg-slate-100 text-slate-700 border border-slate-200" },
    { key: "soft_skills", label: "Soft Skills", cls: "bg-emerald-50 text-emerald-700 border border-emerald-100" },
  ];

  let isEditingSkills = false;
  let draftSkills = null;
  const editSkillsBtn = document.getElementById("btn-edit-skills");

  function renderPillsGroup(title, items, badgeClass, catKey = null) {
    if (!items || !items.length) return "";
    return `
      <div>
        <span class="text-[10px] font-bold uppercase tracking-wider text-muted block mb-1.5">${escapeHtml(title)} (${items.length})</span>
        <div class="flex flex-wrap gap-1.5">
          ${items.map((item, idx) => `
            <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold ${badgeClass}">
              ${escapeHtml(item)}
              ${isEditingSkills && catKey ? `<button type="button" data-remove-cat="${escapeHtml(catKey)}" data-remove-idx="${idx}" class="ml-0.5 text-current opacity-60 hover:opacity-100 font-bold leading-none" title="Remove skill">×</button>` : ""}
            </span>
          `).join("")}
        </div>
      </div>
    `;
  }

  function renderSkillsPanel(resume) {
    if (!skillsBody || !skillsPill) return;
    if (!resume) {
      if (editSkillsBtn) editSkillsBtn.classList.add("hidden");
      skillsPill.textContent = "Pending";
      skillsPill.className = "text-[11px] font-semibold text-muted";
      skillsBody.innerHTML = `<p class="py-4 text-center text-muted">Upload a resume to automatically extract Programming Languages, Frontend, Backend, Databases, AI/ML, Tools &amp; Platforms, and Soft Skills.</p>`;
      return;
    }

    const s = isEditingSkills && draftSkills ? draftSkills : getSkillsObj(resume);
    if (editSkillsBtn) {
      editSkillsBtn.classList.remove("hidden");
      editSkillsBtn.textContent = isEditingSkills ? "Cancel" : "Edit Skills";
      editSkillsBtn.onclick = () => {
        if (isEditingSkills) {
          isEditingSkills = false;
          draftSkills = null;
        } else {
          isEditingSkills = true;
          const base = getSkillsObj(resume);
          draftSkills = JSON.parse(JSON.stringify(base));
        }
        renderSkillsPanel(resume);
      };
    }

    const catTotal = SKILL_CATEGORIES.reduce((acc, c) => acc + ((s[c.key] || []).length), 0);
    const totalCount = Math.max(catTotal, (s.all_skills || []).length);

    if (!isEditingSkills && totalCount === 0) {
      skillsPill.textContent = resume.upload_status === "parsed" ? "No Matches" : "Not Parsed";
      skillsPill.className = "text-[11px] font-semibold text-amber-700";
      skillsBody.innerHTML = `<p class="py-4 text-center text-amber-700 text-[11px]">No recognizable skills found yet. Try clicking <strong>Re-Analyze</strong> or <strong>Edit Skills</strong> to add your skills manually.</p>`;
      return;
    }

    skillsPill.textContent = `${s.all_skills.length || totalCount} Skills`;
    skillsPill.className = "text-[11px] font-semibold text-emerald-700";

    const insightsHtml = !isEditingSkills && (s.primary_domain || s.experience_level || (s.strongest_skills || []).length || (s.project_skills || []).length || (s.skills_to_improve || []).length)
      ? `
        <div class="p-3 rounded-xl bg-slate-50 border border-border space-y-2 text-[11px]">
          <div class="flex items-center justify-between gap-2">
            <span class="text-muted font-medium">Primary Domain</span>
            <span class="font-bold text-text">${escapeHtml(s.primary_domain || "—")}</span>
          </div>
          ${s.experience_level ? `
            <div class="flex items-center justify-between gap-2">
              <span class="text-muted font-medium">Experience Level</span>
              <span class="font-semibold text-primary">${escapeHtml(s.experience_level)}</span>
            </div>
          ` : ""}
          ${(s.strongest_skills || []).length ? `
            <div>
              <span class="text-[10px] font-bold uppercase tracking-wider text-muted block mb-1">Strongest Skills</span>
              <div class="flex flex-wrap gap-1">${s.strongest_skills.slice(0, 6).map(x => `<span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-semibold">${escapeHtml(x)}</span>`).join("")}</div>
            </div>
          ` : ""}
          ${(s.project_skills || []).length ? `
            <div>
              <span class="text-[10px] font-bold uppercase tracking-wider text-muted block mb-1">Project Skills</span>
              <div class="flex flex-wrap gap-1">${s.project_skills.slice(0, 6).map(x => `<span class="px-2 py-0.5 rounded bg-blue-50 text-primary border border-blue-100 text-[10px] font-semibold">${escapeHtml(x)}</span>`).join("")}</div>
            </div>
          ` : ""}
          ${(s.skills_to_improve || []).length ? `
            <div>
              <span class="text-[10px] font-bold uppercase tracking-wider text-muted block mb-1">Skills to Explore</span>
              <div class="flex flex-wrap gap-1">${s.skills_to_improve.slice(0, 5).map(x => `<span class="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-semibold">${escapeHtml(x)}</span>`).join("")}</div>
            </div>
          ` : ""}
        </div>
      `
      : "";

    const editorHtml = isEditingSkills
      ? `
        <div class="p-3 rounded-xl bg-blue-50/60 border border-blue-200 space-y-2">
          <span class="text-[10px] font-bold uppercase tracking-wider text-primary block">Add a Missing Skill</span>
          <select id="skill-add-category" class="w-full px-2.5 py-1.5 rounded-lg border border-border bg-white text-xs text-text">
            ${SKILL_CATEGORIES.map(c => `<option value="${c.key}">${c.label}</option>`).join("")}
          </select>
          <div class="flex gap-1.5">
            <input id="skill-add-input" type="text" placeholder="e.g. GraphQL, PyTorch..." class="flex-1 px-2.5 py-1.5 rounded-lg border border-border bg-white text-xs text-text focus:outline-none focus:ring-2 focus:ring-primary/20" />
            <button type="button" id="skill-add-btn" class="px-3 py-1.5 rounded-lg bg-primary text-white text-xs font-semibold hover:bg-primary-hover">Add</button>
          </div>
          <button type="button" id="skill-save-btn" class="w-full mt-1 py-2 rounded-lg bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700 transition-colors">
            Save Updated Skills
          </button>
        </div>
      `
      : "";

    const groupsHtml = SKILL_CATEGORIES.map(c => renderPillsGroup(c.label, s[c.key] || [], c.cls, c.key)).filter(Boolean).join("");
    const fallbackLegacy = !groupsHtml && (s.frameworks_and_tools || []).length
      ? renderPillsGroup("Frameworks & Tools", s.frameworks_and_tools, "bg-purple-50 text-purple-700 border border-purple-100")
      : "";

    skillsBody.innerHTML = insightsHtml + editorHtml + groupsHtml + fallbackLegacy;

    if (isEditingSkills) {
      // Remove skill tag handlers
      skillsBody.querySelectorAll("button[data-remove-cat]").forEach(btn => {
        btn.onclick = () => {
          const cat = btn.dataset.removeCat;
          const idx = Number(btn.dataset.removeIdx);
          if (draftSkills && Array.isArray(draftSkills[cat])) {
            draftSkills[cat].splice(idx, 1);
            renderSkillsPanel(resume);
          }
        };
      });

      const addBtn = document.getElementById("skill-add-btn");
      const addInput = document.getElementById("skill-add-input");
      const addCat = document.getElementById("skill-add-category");
      const doAdd = () => {
        const val = (addInput?.value || "").trim();
        const cat = addCat?.value || "programming_languages";
        if (!val || !draftSkills) return;
        draftSkills[cat] = draftSkills[cat] || [];
        if (!draftSkills[cat].some(x => x.toLowerCase() === val.toLowerCase())) {
          draftSkills[cat].push(val);
        }
        renderSkillsPanel(resume);
      };
      if (addBtn) addBtn.onclick = doAdd;
      if (addInput) addInput.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); doAdd(); } });

      const saveBtn = document.getElementById("skill-save-btn");
      if (saveBtn) {
        saveBtn.onclick = async () => {
          saveBtn.disabled = true;
          saveBtn.textContent = "Saving…";
          try {
            const payload = {};
            SKILL_CATEGORIES.forEach(c => { payload[c.key] = draftSkills[c.key] || []; });
            const resp = await fetch(`/api/v1/resumes/${encodeURIComponent(resume.id)}/skills`, {
              method: "PATCH",
              headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
              body: JSON.stringify(payload),
            });
            if (!resp.ok) {
              const err = await resp.json().catch(() => ({}));
              showError(err.detail || "Failed to save updated skills.");
              saveBtn.disabled = false;
              saveBtn.textContent = "Save Updated Skills";
              return;
            }
            isEditingSkills = false;
            draftSkills = null;
            await loadResumes(resume.id);
          } catch (err) {
            showError("Network error saving skills: " + err.message);
            saveBtn.disabled = false;
            saveBtn.textContent = "Save Updated Skills";
          }
        };
      }
    }
  }

  function renderAnalysisOverview(resume) {
    if (!analysisBody) return;
    if (!resume) {
      if (activeSubtitle) activeSubtitle.textContent = "Upload a PDF or DOCX resume to generate your live analysis.";
      if (parsingBadge) {
        parsingBadge.textContent = "Waiting for Resume";
        parsingBadge.className = "px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-600 border border-slate-200";
      }
      if (reanalyzeBtn) reanalyzeBtn.classList.add("hidden");
      analysisBody.innerHTML = `
        <div class="py-8 text-center text-xs text-muted space-y-2">
          <span class="material-symbols-outlined text-[32px] text-slate-300 block">description</span>
          <p>No analyzed resume yet. Upload a PDF or DOCX resume above to view your ATS Readability Score, extracted skills, education, experience, and projects.</p>
        </div>
      `;
      if (sectionsCard) sectionsCard.classList.add("hidden");
      return;
    }

    selectedResumeId = resume.id;
    const isParsed = resume.upload_status === "parsed" || resume.upload_status === "verified";
    const score = Number(resume.ats_score || 0);
    const hasRealScore = isParsed && score > 0;
    const colors = atsColorClass(hasRealScore ? score : 0);
    const uploadedDate = resume.uploaded_at ? new Date(resume.uploaded_at).toLocaleString() : "";

    if (activeSubtitle) {
      activeSubtitle.textContent = `${resume.original_filename} • ${formatSize(resume.file_size)}${uploadedDate ? " • " + uploadedDate : ""}`;
    }
    if (parsingBadge) {
      if (hasRealScore) {
        parsingBadge.textContent = "Parsed & Analyzed";
        parsingBadge.className = "px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200";
      } else {
        parsingBadge.textContent = "Analysis Needed";
        parsingBadge.className = "px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-700 border border-amber-200";
      }
    }
    if (reanalyzeBtn) {
      reanalyzeBtn.classList.remove("hidden");
      reanalyzeBtn.classList.add("inline-flex");
      reanalyzeBtn.onclick = () => triggerReanalyze(resume.id, resume.original_filename);
    }

    const s = getSkillsObj(resume);
    const scoreLabel = hasRealScore ? `${Math.round(score)} / 100` : "Not Analyzed";
    const expLabel = resume.experience_years > 0 ? `${resume.experience_years} yrs` : "Entry Level";
    const roleLabel = resume.detected_role || "Not detected";
    const pagesWords = `${resume.page_count || 0} pg • ${resume.word_count || 0} words`;

    const summaryHtml = resume.summary
      ? `<div class="p-3.5 rounded-xl bg-slate-50 border border-border space-y-1">
           <span class="text-[10px] font-bold uppercase tracking-wider text-muted block">Professional Summary</span>
           <p class="text-xs text-slate-700 leading-relaxed">${escapeHtml(resume.summary)}</p>
         </div>`
      : "";

    const contactItems = [
      resume.candidate_name ? `<div class="flex items-center gap-1.5 text-text font-semibold"><span class="material-symbols-outlined text-[15px] text-primary">badge</span>${escapeHtml(resume.candidate_name)}</div>` : "",
      resume.email ? `<div class="flex items-center gap-1.5 text-slate-700"><span class="material-symbols-outlined text-[15px] text-primary">mail</span>${escapeHtml(resume.email)}</div>` : "",
      resume.phone ? `<div class="flex items-center gap-1.5 text-slate-700"><span class="material-symbols-outlined text-[15px] text-primary">call</span>${escapeHtml(resume.phone)}</div>` : "",
    ].filter(Boolean).join("");

    const warningHtml = !hasRealScore
      ? `<div class="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-[11px] flex items-center justify-between gap-3">
           <span>This resume has not been analyzed yet. Click <strong>Re-Analyze</strong> to run PDF text extraction and generate the 100-point ATS breakdown.</span>
         </div>`
      : "";

    const breakdown = resume.ats_breakdown && Array.isArray(resume.ats_breakdown.categories)
      ? resume.ats_breakdown
      : null;

    const breakdownHtml = (hasRealScore && breakdown)
      ? `
        <div class="p-4 rounded-xl bg-slate-50/70 border border-border space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-1">
            <span class="text-[11px] font-bold uppercase tracking-wider text-text flex items-center gap-1.5">
              <span class="material-symbols-outlined text-[16px] text-primary">bar_chart</span>
              ATS Score Breakdown (${escapeHtml(breakdown.domain || roleLabel)})
            </span>
            <span class="text-[11px] font-bold text-primary">${Math.round(breakdown.total_score || score)} / 100 pts</span>
          </div>
          <div class="space-y-2.5">
            ${breakdown.categories.map(cat => {
              const pct = Math.min(100, Math.round(cat.percentage || ((cat.score / cat.max_score) * 100)));
              const barColor = cat.status === "strong" ? "bg-emerald-500" : (cat.status === "good" ? "bg-primary" : (cat.status === "needs_work" ? "bg-amber-500" : "bg-red-400"));
              const txtColor = cat.status === "strong" ? "text-emerald-700" : (cat.status === "good" ? "text-primary" : (cat.status === "needs_work" ? "text-amber-700" : "text-red-600"));
              return `
                <div class="space-y-1">
                  <div class="flex items-center justify-between gap-2 text-[11px]">
                    <span class="font-semibold text-text">${escapeHtml(cat.label)}</span>
                    <span class="font-bold ${txtColor}">${cat.score} / ${cat.max_score}</span>
                  </div>
                  <div class="w-full h-1.5 rounded-full bg-slate-200 overflow-hidden">
                    <div class="h-full ${barColor} rounded-full transition-all duration-300" style="width:${pct}%;"></div>
                  </div>
                  <p class="text-[10px] text-muted leading-snug">${escapeHtml(cat.reason || "")}</p>
                </div>
              `;
            }).join("")}
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          ${(breakdown.missing_sections || []).length ? `
            <div class="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200 space-y-1.5">
              <span class="text-[10px] font-bold uppercase tracking-wider text-amber-800 block">Missing Sections</span>
              <div class="flex flex-wrap gap-1.5">
                ${breakdown.missing_sections.map(sec => `<span class="px-2 py-0.5 rounded-md bg-white border border-amber-200 text-amber-800 text-[10px] font-semibold">${escapeHtml(sec)}</span>`).join("")}
              </div>
            </div>
          ` : ""}
          ${(breakdown.missing_keywords || []).length ? `
            <div class="p-3.5 rounded-xl bg-red-50/60 border border-red-200 space-y-1.5">
              <span class="text-[10px] font-bold uppercase tracking-wider text-red-800 block">Missing Domain Keywords</span>
              <div class="flex flex-wrap gap-1.5">
                ${breakdown.missing_keywords.map(kw => `<span class="px-2 py-0.5 rounded-md bg-white border border-red-200 text-red-700 text-[10px] font-semibold">${escapeHtml(kw)}</span>`).join("")}
              </div>
            </div>
          ` : ""}
        </div>

        ${(breakdown.recommendations || []).length ? `
          <div class="p-3.5 rounded-xl bg-blue-50/50 border border-blue-100 space-y-1.5">
            <span class="text-[10px] font-bold uppercase tracking-wider text-primary block">Improvement Recommendations</span>
            <ul class="list-disc pl-4 space-y-1 text-[11px] text-slate-700">
              ${breakdown.recommendations.map(rec => `<li>${escapeHtml(rec)}</li>`).join("")}
            </ul>
          </div>
        ` : ""}

        <p class="text-[10px] text-muted italic">
          ${escapeHtml(breakdown.disclaimer || "Internal resume quality and readability score — not a guarantee of how an external ATS will rank this resume.")}
        </p>
      `
      : "";

    analysisBody.innerHTML = `
      <div class="space-y-4">
        ${warningHtml}
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="p-3.5 rounded-xl border ${colors.bg} space-y-1.5">
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted block">ATS Readability Score</span>
            <div class="text-xl font-extrabold ${colors.text}">${scoreLabel}</div>
            <div class="w-full h-1.5 rounded-full bg-white/80 overflow-hidden">
              <div class="h-full ${colors.bar} rounded-full transition-all duration-300" style="width:${hasRealScore ? Math.min(100, Math.round(score)) : 0}%;"></div>
            </div>
          </div>
          <div class="p-3.5 rounded-xl bg-slate-50 border border-border space-y-1">
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted block">Matched Role</span>
            <div class="text-sm font-bold text-text">${escapeHtml(roleLabel)}</div>
            <span class="text-[11px] text-muted">${s.all_skills.length} technical skills</span>
          </div>
          <div class="p-3.5 rounded-xl bg-slate-50 border border-border space-y-1">
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted block">Experience</span>
            <div class="text-sm font-bold text-text">${escapeHtml(expLabel)}</div>
            <span class="text-[11px] text-muted">${(resume.work_experience || []).length} work / ${(resume.internships || []).length} intern</span>
          </div>
          <div class="p-3.5 rounded-xl bg-slate-50 border border-border space-y-1">
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted block">Document Metrics</span>
            <div class="text-sm font-bold text-text">${escapeHtml(pagesWords)}</div>
            <span class="text-[11px] text-muted">${(resume.education_items || []).length} education • ${(resume.project_items || []).length} projects</span>
          </div>
        </div>
        ${contactItems ? `<div class="flex flex-wrap items-center gap-4 px-3.5 py-2.5 rounded-xl bg-blue-50/50 border border-blue-100 text-xs">${contactItems}</div>` : ""}
        ${summaryHtml}
        ${breakdownHtml}
      </div>
    `;

    // Render Extracted Resume Details Section
    if (sectionsCard && sectionsBody) {
      const edu = Array.isArray(resume.education_items) ? resume.education_items : [];
      const work = Array.isArray(resume.work_experience) ? resume.work_experience : [];
      const interns = Array.isArray(resume.internships) ? resume.internships : [];
      const projects = Array.isArray(resume.project_items) ? resume.project_items : [];
      const certs = Array.isArray(resume.certification_items) ? resume.certification_items : [];

      if (edu.length || work.length || interns.length || projects.length || certs.length) {
        sectionsCard.classList.remove("hidden");
        if (sectionsFilename) sectionsFilename.textContent = resume.original_filename;

        const parts = [];
        if (work.length) {
          parts.push(`
            <div class="space-y-2">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[15px] text-primary">work</span>Work Experience
              </h3>
              <div class="space-y-2">
                ${work.map(w => `
                  <div class="p-3 rounded-xl bg-slate-50 border border-border space-y-1">
                    <div class="flex items-center justify-between gap-2">
                      <span class="font-bold text-text">${escapeHtml(w.title || "Role")}</span>
                      ${w.duration ? `<span class="text-[10px] font-semibold text-primary bg-blue-50 px-2 py-0.5 rounded-full shrink-0">${escapeHtml(w.duration)}</span>` : ""}
                    </div>
                    ${(w.details || []).length ? `<ul class="list-disc pl-4 text-slate-600 space-y-0.5">${w.details.map(d => `<li>${escapeHtml(d)}</li>`).join("")}</ul>` : ""}
                  </div>
                `).join("")}
              </div>
            </div>
          `);
        }
        if (interns.length) {
          parts.push(`
            <div class="space-y-2">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[15px] text-primary">school</span>Internship Experience
              </h3>
              <div class="space-y-2">
                ${interns.map(w => `
                  <div class="p-3 rounded-xl bg-slate-50 border border-border space-y-1">
                    <div class="flex items-center justify-between gap-2">
                      <span class="font-bold text-text">${escapeHtml(w.title || "Internship")}</span>
                      ${w.duration ? `<span class="text-[10px] font-semibold text-purple-700 bg-purple-50 px-2 py-0.5 rounded-full shrink-0">${escapeHtml(w.duration)}</span>` : ""}
                    </div>
                    ${(w.details || []).length ? `<ul class="list-disc pl-4 text-slate-600 space-y-0.5">${w.details.map(d => `<li>${escapeHtml(d)}</li>`).join("")}</ul>` : ""}
                  </div>
                `).join("")}
              </div>
            </div>
          `);
        }
        if (edu.length) {
          parts.push(`
            <div class="space-y-2">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[15px] text-primary">menu_book</span>Education
              </h3>
              <div class="space-y-1.5">
                ${edu.map(e => `
                  <div class="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-50 border border-border">
                    <span class="font-semibold text-text">${escapeHtml(e.degree || e.raw_line || "")}</span>
                    ${e.year ? `<span class="text-[10px] font-semibold text-muted shrink-0">${escapeHtml(e.year)}</span>` : ""}
                  </div>
                `).join("")}
              </div>
            </div>
          `);
        }
        if (projects.length) {
          parts.push(`
            <div class="space-y-2">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[15px] text-primary">code</span>Projects
              </h3>
              <div class="space-y-2">
                ${projects.map(p => `
                  <div class="p-3 rounded-xl bg-slate-50 border border-border space-y-1.5">
                    <span class="font-bold text-text block">${escapeHtml(p.title || "Project")}</span>
                    ${p.description ? `<p class="text-slate-600 leading-relaxed">${escapeHtml(p.description)}</p>` : ""}
                    ${(p.technologies || []).length ? `<div class="flex flex-wrap gap-1">${p.technologies.map(t => `<span class="px-2 py-0.5 rounded bg-blue-50 text-primary text-[10px] font-semibold">${escapeHtml(t)}</span>`).join("")}</div>` : ""}
                  </div>
                `).join("")}
              </div>
            </div>
          `);
        }
        if (certs.length) {
          parts.push(`
            <div class="space-y-2">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
                <span class="material-symbols-outlined text-[15px] text-primary">workspace_premium</span>Certifications
              </h3>
              <div class="flex flex-wrap gap-1.5">
                ${certs.map(c => `<span class="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">${escapeHtml(c)}</span>`).join("")}
              </div>
            </div>
          `);
        }

        sectionsBody.innerHTML = parts.join("");
      } else {
        sectionsCard.classList.add("hidden");
      }
    }
  }

  function renderResumesTable(resumes) {
    if (!tableBody) return;
    if (countBadge) {
      countBadge.textContent = `${resumes.length} ${resumes.length === 1 ? "resume" : "resumes"}`;
    }
    if (!resumes.length) {
      tableBody.innerHTML = `<tr><td colspan="5" class="py-8 text-center text-muted text-xs">No resumes uploaded yet. Upload your first PDF or DOCX resume above.</td></tr>`;
      return;
    }

    tableBody.innerHTML = resumes.map(r => {
      const d = r.uploaded_at ? new Date(r.uploaded_at).toLocaleDateString() : "";
      const isPrimary = Boolean(r.is_primary);
      const isParsed = r.upload_status === "parsed" && Number(r.ats_score || 0) > 0;
      const atsHtml = isParsed
        ? `<span class="inline-flex items-center gap-1 font-bold text-primary"><span class="material-symbols-outlined text-[14px]">verified</span>${Math.round(r.ats_score)}/100</span>`
        : `<span class="text-amber-700 font-semibold text-[11px]">Pending Analysis</span>`;
      const statusBadge = isPrimary
        ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-50 text-primary border border-blue-100">Primary Active</span>`
        : `<span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-600">Stored</span>`;

      return `
        <tr class="hover:bg-slate-50 transition-colors cursor-pointer ${selectedResumeId === r.id ? "bg-blue-50/40" : ""}" data-row-id="${escapeHtml(r.id)}">
          <td class="py-3 px-3">
            <div class="flex items-center gap-2.5 min-w-[200px]">
              <span class="material-symbols-outlined text-[20px] ${isPrimary ? "text-primary" : "text-slate-400"} shrink-0">
                ${String(r.original_filename || "").toLowerCase().endsWith(".pdf") ? "picture_as_pdf" : "description"}
              </span>
              <div class="min-w-0">
                <span class="font-semibold block text-text truncate">${escapeHtml(r.original_filename)}</span>
                <span class="text-[10px] text-muted">${escapeHtml(d)} • ${formatSize(r.file_size)}</span>
              </div>
            </div>
          </td>
          <td class="py-3 px-3 font-medium text-slate-700 whitespace-nowrap">${escapeHtml(r.detected_role || "—")}</td>
          <td class="py-3 px-3 whitespace-nowrap">${atsHtml}</td>
          <td class="py-3 px-3 whitespace-nowrap">${statusBadge}</td>
          <td class="py-3 px-3 text-right whitespace-nowrap">
            <div class="inline-flex items-center justify-end gap-1">
              <button type="button" data-action="analyze" data-id="${escapeHtml(r.id)}" data-name="${escapeHtml(r.original_filename)}" class="px-2 py-1 rounded-lg border border-blue-200 bg-blue-50 text-primary hover:bg-blue-100 text-[11px] font-semibold">Analyze</button>
              <button type="button" data-action="download" data-id="${escapeHtml(r.id)}" data-name="${escapeHtml(r.original_filename)}" class="px-2 py-1 rounded-lg border border-border bg-white text-slate-700 hover:bg-slate-100 text-[11px] font-semibold">Download</button>
              ${!isPrimary ? `<button type="button" data-action="primary" data-id="${escapeHtml(r.id)}" class="px-2 py-1 rounded-lg border border-border bg-white text-slate-700 hover:bg-slate-100 text-[11px] font-semibold">Set Primary</button>` : ""}
              <button type="button" data-action="replace" data-id="${escapeHtml(r.id)}" class="px-2 py-1 rounded-lg border border-border bg-white text-slate-700 hover:bg-slate-100 text-[11px] font-semibold">Replace</button>
              <button type="button" data-action="delete" data-id="${escapeHtml(r.id)}" data-name="${escapeHtml(r.original_filename)}" class="px-2 py-1 rounded-lg border border-red-200 bg-red-50 text-red-700 hover:bg-red-100 text-[11px] font-semibold">Delete</button>
            </div>
          </td>
        </tr>
      `;
    }).join("");
  }

  async function downloadResumeFile(id, filename) {
    try {
      const resp = await fetch(`/api/v1/resumes/download/${encodeURIComponent(id)}`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        showError(err.detail || "Unable to download resume file.");
        return;
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename || "resume.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showError("Network error downloading resume: " + err.message);
    }
  }

  async function triggerReanalyze(id, filename) {
    clearError();
    showProgress(filename || "Resume", 0, 50, "Running PDF text extraction & AI analysis…");
    try {
      const resp = await fetch(`/api/v1/resumes/${encodeURIComponent(id)}/extract-skills`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        hideProgress();
        showError(err.detail || "Failed to analyze resume.");
        return;
      }
      showProgress(filename || "Resume", 0, 100, "Analysis complete! Updating dashboard…");
      await loadResumes(id);
      setTimeout(hideProgress, 900);
    } catch (err) {
      hideProgress();
      showError("Network error during resume analysis: " + err.message);
    }
  }

  async function loadResumes(preferId = null) {
    if (!token) {
      renderAnalysisOverview(null);
      renderSkillsPanel(null);
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="5" class="py-8 text-center text-muted text-xs">Please <a href="/login" class="text-primary font-semibold underline">log in</a> as a candidate to upload and view resumes.</td></tr>`;
      }
      return;
    }

    try {
      const res = await fetch("/api/v1/resumes/my-resumes", {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        showError(err.detail || "Failed to load uploaded resumes.");
        return;
      }
      allResumes = await res.json();
      const active =
        (preferId && allResumes.find(r => r.id === preferId)) ||
        allResumes.find(r => r.is_primary) ||
        allResumes[0] ||
        null;

      renderAnalysisOverview(active);
      renderSkillsPanel(active);
      renderResumesTable(allResumes);
    } catch (err) {
      showError("Network error loading resumes: " + err.message);
    }
  }

  async function handleFileUpload(file) {
    if (!file) return;
    clearError();

    if (!token) {
      showError("Please log in as a candidate first to upload resumes.");
      setTimeout(() => { window.location.href = "/login"; }, 1200);
      return;
    }

    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      showError("Invalid file format. SmartHire AI supports PDF (.pdf) and Word (.docx) resumes.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      showError("File size exceeds the 5 MB limit. Please upload a smaller file.");
      return;
    }

    showProgress(file.name, file.size, 30, "Uploading resume & extracting text…");
    const formData = new FormData();
    formData.append("file", file);
    formData.append("is_primary", "true");
    const domainSelect = document.getElementById("target-domain-select");
    if (domainSelect && domainSelect.value) {
      formData.append("target_role", domainSelect.value);
    }

    try {
      const resp = await fetch("/api/v1/resumes/upload", {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` },
        body: formData,
      });

      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        hideProgress();
        showError(err.detail || "Resume upload or parsing failed.");
        return;
      }

      const uploaded = await resp.json();
      const skillsCount = getSkillsObj(uploaded).all_skills.length;
      showProgress(
        uploaded.original_filename || file.name,
        uploaded.file_size || file.size,
        100,
        `Analysis complete! ATS ${Math.round(uploaded.ats_score || 0)}/100 • ${skillsCount} skills extracted`
      );
      renderAnalysisOverview(uploaded);
      renderSkillsPanel(uploaded);
      await loadResumes(uploaded.id);
      setTimeout(hideProgress, 1200);
    } catch (err) {
      hideProgress();
      showError("Network error during upload: " + err.message);
    } finally {
      if (fileInput) fileInput.value = "";
    }
  }

  // File input & Replace handlers
  if (fileInput) {
    fileInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (file) handleFileUpload(file);
    });
  }

  if (replaceFileInput) {
    replaceFileInput.addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file || !targetReplaceId) return;
      clearError();
      showProgress(file.name, file.size, 40, "Replacing resume & re-running AI analysis…");
      const formData = new FormData();
      formData.append("file", file);
      try {
        const resp = await fetch(`/api/v1/resumes/${encodeURIComponent(targetReplaceId)}`, {
          method: "PUT",
          headers: { "Authorization": `Bearer ${token}` },
          body: formData,
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          hideProgress();
          showError(err.detail || "Failed to replace resume.");
          return;
        }
        const updated = await resp.json();
        showProgress(updated.original_filename, updated.file_size, 100, "Replacement & analysis complete!");
        await loadResumes(updated.id);
        setTimeout(hideProgress, 1000);
      } catch (err) {
        hideProgress();
        showError("Network error replacing resume: " + err.message);
      } finally {
        replaceFileInput.value = "";
        targetReplaceId = null;
      }
    });
  }

  // Drag & drop support
  if (dropZone) {
    ["dragenter", "dragover"].forEach(evt => {
      dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.add("border-primary", "bg-blue-50/50");
      });
    });
    ["dragleave", "drop"].forEach(evt => {
      dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropZone.classList.remove("border-primary", "bg-blue-50/50");
      });
    });
    dropZone.addEventListener("drop", (e) => {
      const file = e.dataTransfer && e.dataTransfer.files[0];
      if (file) handleFileUpload(file);
    });
  }

  // Table delegated click handler
  if (tableBody) {
    tableBody.addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-action]");
      if (btn) {
        e.stopPropagation();
        const action = btn.dataset.action;
        const id = btn.dataset.id;
        const name = btn.dataset.name;
        if (action === "analyze") {
          await triggerReanalyze(id, name);
        } else if (action === "download") {
          await downloadResumeFile(id, name);
        } else if (action === "primary") {
          const resp = await fetch(`/api/v1/resumes/${encodeURIComponent(id)}/set-primary`, {
            method: "PATCH",
            headers: { "Authorization": `Bearer ${token}` },
          });
          if (resp.ok) await loadResumes(id);
        } else if (action === "replace") {
          targetReplaceId = id;
          if (replaceFileInput) replaceFileInput.click();
        } else if (action === "delete") {
          if (confirm(`Delete resume "${name}"?`)) {
            const resp = await fetch(`/api/v1/resumes/${encodeURIComponent(id)}`, {
              method: "DELETE",
              headers: { "Authorization": `Bearer ${token}` },
            });
            if (resp.ok) await loadResumes();
          }
        }
        return;
      }

      const row = e.target.closest("tr[data-row-id]");
      if (row) {
        const picked = allResumes.find(r => r.id === row.dataset.rowId);
        if (picked) {
          renderAnalysisOverview(picked);
          renderSkillsPanel(picked);
          renderResumesTable(allResumes);
        }
      }
    });
  }

  await loadResumes();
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

    // Live Webcam State (Real MediaDevices Stream — No Static Image)
    let isCamActive = false;
    let candidateWebcamStream = null;
    let availableVideoDevices = [];
    let selectedVideoDeviceId = null;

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

    // Real Webcam Controls (MediaDevices.getUserMedia — audio:false so mic is never disturbed)
    function updateCamOverlay({ state = "off", text = "Camera off", icon = "videocam_off" } = {}) {
      const videoEl = document.getElementById("candidate-webcam-video");
      const loadingEl = document.getElementById("candidate-cam-loading");
      const statusEl = document.getElementById("candidate-cam-status");
      const statusIcon = document.getElementById("candidate-cam-status-icon");
      const statusText = document.getElementById("candidate-cam-status-text");
      const camIcon = camBtn ? camBtn.querySelector(".material-symbols-outlined") : null;

      if (state === "live") {
        if (videoEl) videoEl.classList.remove("hidden");
        if (loadingEl) loadingEl.classList.add("hidden");
        if (statusEl) statusEl.classList.add("hidden");
        if (camBtn) {
          camBtn.classList.remove("bg-slate-200", "text-slate-600");
          camBtn.classList.add("bg-card", "text-text");
          camBtn.title = "Turn Camera Off";
        }
        if (camIcon) camIcon.innerText = "videocam";
      } else if (state === "loading") {
        if (videoEl) videoEl.classList.add("hidden");
        if (loadingEl) loadingEl.classList.remove("hidden");
        if (statusEl) statusEl.classList.add("hidden");
        if (camIcon) camIcon.innerText = "videocam";
      } else {
        if (videoEl) videoEl.classList.add("hidden");
        if (loadingEl) loadingEl.classList.add("hidden");
        if (statusEl) statusEl.classList.remove("hidden");
        if (statusIcon) statusIcon.innerText = icon;
        if (statusText) statusText.innerText = text;
        if (camBtn) {
          camBtn.classList.add("bg-slate-200", "text-slate-600");
          camBtn.classList.remove("bg-card", "text-text");
          camBtn.title = "Turn Camera On";
        }
        if (camIcon) camIcon.innerText = "videocam_off";
      }
    }

    async function refreshVideoDevices() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        availableVideoDevices = devices.filter(d => d.kind === "videoinput");
        const switchBtn = document.getElementById("candidate-cam-switch-btn");
        if (switchBtn) {
          if (availableVideoDevices.length > 1 && isCamActive) {
            switchBtn.classList.remove("hidden");
          } else {
            switchBtn.classList.add("hidden");
          }
        }
      } catch (e) {}
    }

    function stopCandidateWebcam(statusText = "Camera off") {
      if (candidateWebcamStream) {
        try { candidateWebcamStream.getTracks().forEach(t => t.stop()); } catch (e) {}
        candidateWebcamStream = null;
      }
      const videoEl = document.getElementById("candidate-webcam-video");
      if (videoEl) {
        videoEl.srcObject = null;
      }
      isCamActive = false;
      const switchBtn = document.getElementById("candidate-cam-switch-btn");
      if (switchBtn) switchBtn.classList.add("hidden");
      updateCamOverlay({ state: "off", text: statusText, icon: "videocam_off" });
    }

    async function startCandidateWebcam(deviceId = null) {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        isCamActive = false;
        updateCamOverlay({ state: "error", text: "Camera unsupported", icon: "error" });
        return false;
      }

      updateCamOverlay({ state: "loading" });
      if (candidateWebcamStream) {
        try { candidateWebcamStream.getTracks().forEach(t => t.stop()); } catch (e) {}
        candidateWebcamStream = null;
      }

      const videoConstraints = deviceId
        ? { deviceId: { exact: deviceId }, width: { ideal: 640 }, height: { ideal: 360 } }
        : { facingMode: "user", width: { ideal: 640 }, height: { ideal: 360 } };

      try {
        let stream;
        try {
          stream = await navigator.mediaDevices.getUserMedia({ video: videoConstraints, audio: false });
        } catch (constraintErr) {
          if (constraintErr && constraintErr.name === "OverconstrainedError") {
            stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          } else {
            throw constraintErr;
          }
        }

        candidateWebcamStream = stream;
        const activeTrack = stream.getVideoTracks()[0];
        if (activeTrack && activeTrack.getSettings) {
          selectedVideoDeviceId = activeTrack.getSettings().deviceId || deviceId;
        }

        const videoEl = document.getElementById("candidate-webcam-video");
        if (videoEl) {
          videoEl.srcObject = stream;
          await videoEl.play();
        }
        isCamActive = true;
        updateCamOverlay({ state: "live" });
        await refreshVideoDevices();
        return true;
      } catch (err) {
        isCamActive = false;
        let msg = "Camera unavailable";
        if (err && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError")) {
          msg = "Permission denied";
        } else if (err && (err.name === "NotFoundError" || err.name === "DevicesNotFoundError")) {
          msg = "No camera found";
        } else if (err && (err.name === "NotReadableError" || err.name === "TrackStartError")) {
          msg = "Camera in use";
        }
        updateCamOverlay({ state: "error", text: msg, icon: "videocam_off" });
        console.warn("Candidate webcam error:", err);
        return false;
      }
    }

    async function switchCandidateCamera() {
      await refreshVideoDevices();
      if (availableVideoDevices.length < 2) return;
      const curIdx = availableVideoDevices.findIndex(d => d.deviceId === selectedVideoDeviceId);
      const nextIdx = (curIdx + 1) % availableVideoDevices.length;
      const nextId = availableVideoDevices[nextIdx].deviceId;
      await startCandidateWebcam(nextId);
    }

    const camSwitchBtn = document.getElementById("candidate-cam-switch-btn");
    if (camSwitchBtn) {
      camSwitchBtn.onclick = () => switchCandidateCamera();
    }

    // Camera toggle button (real live MediaStream ON/OFF)
    if (camBtn) {
      camBtn.onclick = async () => {
        if (isCamActive && candidateWebcamStream) {
          if (eyeConsentGranted) {
            await stopEyeContactTracking(true);
            const eyeToggle = document.getElementById("eye-consent-toggle");
            if (eyeToggle) eyeToggle.checked = false;
          }
          stopCandidateWebcam("Camera off");
        } else {
          await startCandidateWebcam(selectedVideoDeviceId);
        }
      };
    }

    // Auto-start real webcam preview cleanly on room load (never blocks interview if denied)
    updateCamOverlay({ state: "off", text: "Camera off", icon: "videocam_off" });
    if (sessionId) {
      startCandidateWebcam();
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
        if (!isCamActive) startCandidateWebcam();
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
          if (!isCamActive) startCandidateWebcam();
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
          if (!isCamActive) startCandidateWebcam();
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

      // Reuse the live candidate webcam stream instead of opening a duplicate camera stream
      if (!candidateWebcamStream || !isCamActive) {
        const started = await startCandidateWebcam(selectedVideoDeviceId);
        if (!started || !candidateWebcamStream) {
          eyeConsentGranted = false;
          const t = document.getElementById("eye-consent-toggle");
          if (t) t.checked = false;
          updateEyeIndicatorBadge(0, "face_not_detected", false, "Webcam permission denied or unavailable");
          return;
        }
      }

      eyeStream = candidateWebcamStream;
      eyeVideoEl = document.getElementById("candidate-webcam-video");
      eyeConsentGranted = true;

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
      // Keep live candidate webcam preview active unless user explicitly clicks Camera Off
      eyeStream = null;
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
      stopCandidateWebcam("Session ended");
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
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) {
    window.location.href = "/login";
    return;
  }

  let currentAdminId = null;
  let currentUsers = [];
  let currentAuditLogs = [];
  let selectedRoleFilter = "all";
  let selectedUserForRole = null;
  let pendingNewRole = null;
  let searchTimer = null;

  const tbody = document.getElementById("admin-user-table-body");
  const userCountEl = document.getElementById("admin-user-count");
  const searchInput = document.getElementById("admin-user-search");
  const searchClearBtn = document.getElementById("admin-search-clear");
  const roleTabsContainer = document.getElementById("admin-role-tabs");
  const refreshBtn = document.getElementById("admin-refresh-users");
  const auditListEl = document.getElementById("admin-role-audit-list");
  const exportAuditBtn = document.getElementById("admin-export-audit-btn");
  const refreshAllBtn = document.getElementById("admin-refresh-all-btn");

  const profileModal = document.getElementById("view-profile-modal");
  const profileBody = document.getElementById("view-profile-body");
  const profileCloseBtn = document.getElementById("view-profile-close-btn");
  const profileDismissBtn = document.getElementById("view-profile-dismiss-btn");

  const editModal = document.getElementById("edit-role-modal");
  const editNameEl = document.getElementById("edit-role-user-name");
  const editEmailEl = document.getElementById("edit-role-user-email");
  const editCurrentBadge = document.getElementById("edit-role-current-badge");
  const editSelect = document.getElementById("edit-role-new-select");
  const editError = document.getElementById("edit-role-error");
  const editCloseBtn = document.getElementById("edit-role-close-btn");
  const editCancelBtn = document.getElementById("edit-role-cancel-btn");
  const editContinueBtn = document.getElementById("edit-role-continue-btn");

  const confirmModal = document.getElementById("confirm-role-modal");
  const confirmSummary = document.getElementById("confirm-role-summary");
  const confirmBackBtn = document.getElementById("confirm-role-back-btn");
  const confirmSubmitBtn = document.getElementById("confirm-role-submit-btn");

  const toastEl = document.getElementById("admin-toast");
  let toastTimer = null;

  function escapeHtml(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "success") {
    if (!toastEl) return;
    if (toastTimer) clearTimeout(toastTimer);
    const isErr = type === "error";
    toastEl.className = "fixed bottom-6 right-6 z-50 max-w-sm px-4 py-3 rounded-xl border shadow-lg text-xs font-semibold flex items-center gap-2 transition-all " +
      (isErr
        ? "bg-red-50 border-red-200 text-red-800"
        : "bg-emerald-50 border-emerald-200 text-emerald-800");
    toastEl.innerHTML = `<span class="material-symbols-outlined text-[18px]">${isErr ? "error" : "check_circle"}</span><span>${escapeHtml(message)}</span>`;
    toastTimer = setTimeout(() => { toastEl.classList.add("hidden"); }, 4500);
  }

  function formatRole(role) {
    const r = String(role || "").toLowerCase();
    return r ? r.charAt(0).toUpperCase() + r.slice(1) : "Unknown";
  }

  function roleBadgeClass(role) {
    const r = String(role || "").toLowerCase();
    if (r === "admin") return "bg-slate-900 text-white";
    if (r === "recruiter") return "bg-purple-50 text-purple-700 border border-purple-200";
    return "bg-blue-50 text-primary border border-blue-200";
  }

  function getInitials(name, email) {
    const src = (name || email || "U").trim();
    const parts = src.split(/\\s+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
    return src.slice(0, 2).toUpperCase();
  }

  async function authFetch(url, options = {}) {
    const headers = Object.assign({ "Authorization": `Bearer ${token}` }, options.headers || {});
    const res = await fetch(url, Object.assign({}, options, { headers }));
    if (res.status === 401) {
      localStorage.removeItem("smarthire_token");
      showToast("Session expired. Please sign in again.", "error");
      setTimeout(() => { window.location.href = "/login"; }, 1200);
    }
    return res;
  }

  async function loadCurrentAdmin() {
    try {
      const res = await authFetch("/api/v1/users/me");
      if (res.ok) {
        const me = await res.json();
        currentAdminId = me.id;
        document.querySelectorAll("[data-user-name]").forEach(el => {
          el.textContent = me.full_name || me.email || "Administrator";
        });
      }
    } catch (_) {}
  }

  async function loadStats() {
    try {
      const res = await authFetch("/api/v1/users/admin/stats");
      if (!res.ok) return;
      const payload = await res.json();
      const d = payload && payload.data ? payload.data : payload;
      const total = Number(d.total_users ?? 0);
      const candidates = Number(d.candidates ?? 0);
      const recruiters = Number(d.recruiters ?? 0);
      const admins = Number(d.admins ?? 0);
      const active = Number(d.active_users ?? 0);
      const inactive = Number(d.inactive_users ?? d.suspended_users ?? 0);
      const pct = total > 0 ? ((active / total) * 100).toFixed(1) + "%" : "—";

      const totalEl = document.getElementById("admin-total-users");
      const candEl = document.getElementById("admin-candidates-stat");
      const recEl = document.getElementById("admin-recruiters-stat");
      const admEl = document.getElementById("admin-admins-stat");
      const activeEl = document.getElementById("admin-active-users");
      const inactiveEl = document.getElementById("admin-inactive-users");
      const pctEl = document.getElementById("admin-retention-pct");

      if (totalEl) totalEl.textContent = total.toLocaleString();
      if (candEl) candEl.textContent = candidates.toLocaleString();
      if (recEl) recEl.textContent = recruiters.toLocaleString();
      if (admEl) admEl.textContent = admins.toLocaleString();
      if (activeEl) activeEl.textContent = active.toLocaleString();
      if (inactiveEl) inactiveEl.textContent = inactive.toLocaleString();
      if (pctEl) pctEl.textContent = pct;
    } catch (_) {}
  }

  function renderUsers(users) {
    if (!tbody) return;
    if (userCountEl) {
      userCountEl.textContent = `${users.length} ${users.length === 1 ? "user" : "users"} shown`;
    }
    if (!users.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="py-10 text-center text-muted text-xs">No users match your search or role filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = users.map(u => {
      const isSelf = currentAdminId && u.id === currentAdminId;
      const isAdminRole = String(u.role || "").toLowerCase() === "admin";
      const statusStr = String(u.account_status || "active").toLowerCase();
      const isActive = statusStr === "active";
      const statusBadge = isActive
        ? `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200"><span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>Active</span>`
        : `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-red-50 text-red-700 border border-red-200"><span class="w-1.5 h-1.5 rounded-full bg-red-500"></span>${escapeHtml(statusStr.charAt(0).toUpperCase() + statusStr.slice(1))}</span>`;
      const regDate = u.created_at ? new Date(u.created_at).toLocaleDateString() : "—";
      const lastLogin = u.last_login_at ? new Date(u.last_login_at).toLocaleString() : "Never";
      const shortId = String(u.id || "").slice(0, 8);
      const toggleLabel = isActive ? "Deactivate" : "Activate";
      const toggleCls = isActive
        ? "border-red-200 bg-red-50 text-red-700 hover:bg-red-100"
        : "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100";
      const initials = getInitials(u.full_name, u.email);
      const avatarCls = isAdminRole
        ? "bg-slate-200 text-slate-800 border-slate-300"
        : (u.role === "recruiter"
            ? "bg-purple-100 text-purple-700 border-purple-200"
            : "bg-blue-100 text-primary border-blue-200");

      const viewBtn = `<a href="/admin-user-detail?id=${encodeURIComponent(u.id)}" class="px-2.5 py-1 rounded-lg border border-border bg-white text-slate-700 text-[11px] font-semibold hover:bg-slate-50 transition-colors inline-flex items-center" title="Open full user profile & activity history">View Profile</a>`;

      const editBtn = isSelf
        ? `<span class="text-[10px] font-semibold text-muted px-2 py-1 rounded-lg bg-slate-100">You</span>`
        : `<button type="button" data-action="edit-role" data-user-id="${escapeHtml(u.id)}" class="px-2.5 py-1 rounded-lg border border-blue-200 bg-blue-50 text-primary text-[11px] font-semibold hover:bg-blue-100 transition-colors">Edit Role</button>`;

      const statusBtn = isSelf
        ? ""
        : `<button type="button" data-action="toggle-status" data-user-id="${escapeHtml(u.id)}" data-current-status="${escapeHtml(statusStr)}" data-user-email="${escapeHtml(u.email)}" class="px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition-colors ${toggleCls}">${toggleLabel}</button>`;

      return `
        <tr class="hover:bg-slate-50/80 transition-colors">
          <td class="py-3 px-3 whitespace-nowrap">
            <button type="button" data-action="copy-id" data-user-id="${escapeHtml(u.id)}" title="Click to copy full ID: ${escapeHtml(u.id)}" class="font-mono text-[11px] text-slate-600 bg-slate-100 hover:bg-slate-200 px-2 py-0.5 rounded-md border border-slate-200 transition-colors">
              ${escapeHtml(shortId)}…
            </button>
          </td>
          <td class="py-3 px-3 whitespace-nowrap">
            <div class="flex items-center gap-2">
              <div class="w-7 h-7 rounded-full font-bold flex items-center justify-center text-[10px] border shrink-0 ${avatarCls}">${escapeHtml(initials)}</div>
              <span class="font-bold text-text">${escapeHtml(u.full_name || "User")}</span>
            </div>
          </td>
          <td class="py-3 px-3 text-muted whitespace-nowrap">${escapeHtml(u.email)}</td>
          <td class="py-3 px-3 whitespace-nowrap">
            <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold capitalize ${roleBadgeClass(u.role)}">${escapeHtml(formatRole(u.role))}</span>
          </td>
          <td class="py-3 px-3 whitespace-nowrap">${statusBadge}</td>
          <td class="py-3 px-3 text-muted whitespace-nowrap">${escapeHtml(regDate)}</td>
          <td class="py-3 px-3 text-muted whitespace-nowrap text-[11px]">${escapeHtml(lastLogin)}</td>
          <td class="py-3 px-3 text-right whitespace-nowrap">
            <div class="inline-flex items-center justify-end gap-1.5">
              ${viewBtn}
              ${editBtn}
              ${statusBtn}
            </div>
          </td>
        </tr>
      `;
    }).join("");
  }

  async function loadUsers() {
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="7" class="py-10 text-center text-muted text-xs"><span class="inline-flex items-center gap-2"><span class="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin"></span>Loading users…</span></td></tr>`;
    }
    const params = new URLSearchParams();
    const q = searchInput ? searchInput.value.trim() : "";
    const r = selectedRoleFilter || "all";
    if (q) params.set("search", q);
    if (r && r !== "all") params.set("role", r);
    params.set("limit", "200");

    try {
      const res = await authFetch(`/api/v1/users/admin/users?${params.toString()}`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        const msg = err.detail || "Unable to load users directory.";
        if (tbody) {
          tbody.innerHTML = `<tr><td colspan="7" class="py-10 text-center text-red-600 text-xs font-medium">${escapeHtml(msg)}</td></tr>`;
        }
        return;
      }
      currentUsers = await res.json();
      renderUsers(currentUsers);
    } catch (err) {
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-10 text-center text-red-600 text-xs font-medium">Network error loading users. Click Refresh to try again.</td></tr>`;
      }
    }
  }

  async function openViewProfileModal(userId) {
    if (!profileModal || !profileBody) return;
    profileModal.classList.remove("hidden");
    profileBody.innerHTML = `<div class="py-8 text-center text-muted inline-flex w-full justify-center items-center gap-2"><span class="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin"></span>Loading user profile…</div>`;

    try {
      const res = await authFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        profileBody.innerHTML = `<div class="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 font-medium">${escapeHtml(err.detail || "Failed to load user profile.")}</div>`;
        return;
      }
      const u = await res.json();
      const initials = getInitials(u.full_name, u.email);
      const isActive = String(u.account_status || "").toLowerCase() === "active";
      const createdAt = u.created_at ? new Date(u.created_at).toLocaleString() : "—";
      const updatedAt = u.updated_at ? new Date(u.updated_at).toLocaleString() : "—";

      profileBody.innerHTML = `
        <div class="flex items-center gap-3 pb-3 border-b border-border">
          <div class="w-12 h-12 rounded-2xl bg-blue-100 text-primary border border-blue-200 font-extrabold text-base flex items-center justify-center shrink-0">
            ${escapeHtml(initials)}
          </div>
          <div class="min-w-0">
            <div class="text-sm font-bold text-text truncate">${escapeHtml(u.full_name || "User")}</div>
            <div class="text-xs text-muted truncate">${escapeHtml(u.email)}</div>
            <div class="flex items-center gap-1.5 mt-1">
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold capitalize ${roleBadgeClass(u.role)}">${escapeHtml(formatRole(u.role))}</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${isActive ? "bg-emerald-50 text-emerald-700 border border-emerald-200" : "bg-red-50 text-red-700 border border-red-200"} capitalize">${escapeHtml(u.account_status || "active")}</span>
            </div>
          </div>
        </div>
        <div class="space-y-2.5">
          <div class="flex items-start justify-between gap-3">
            <span class="text-muted font-medium">User ID</span>
            <span class="font-mono text-[11px] text-text text-right break-all">${escapeHtml(u.id)}</span>
          </div>
          <div class="flex items-center justify-between gap-3">
            <span class="text-muted font-medium">Phone</span>
            <span class="text-text font-medium">${escapeHtml(u.phone_number || "Not provided")}</span>
          </div>
          <div class="flex items-center justify-between gap-3">
            <span class="text-muted font-medium">Registered On</span>
            <span class="text-text font-medium">${escapeHtml(createdAt)}</span>
          </div>
          <div class="flex items-center justify-between gap-3">
            <span class="text-muted font-medium">Last Updated</span>
            <span class="text-text font-medium">${escapeHtml(updatedAt)}</span>
          </div>
        </div>
      `;
    } catch (_) {
      profileBody.innerHTML = `<div class="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 font-medium">Network error loading profile details.</div>`;
    }
  }

  function closeViewProfileModal() {
    if (profileModal) profileModal.classList.add("hidden");
  }

  async function loadAuditLogs() {
    if (!auditListEl) return;
    try {
      const res = await authFetch("/api/v1/users/admin/role-audit-logs?limit=25");
      if (!res.ok) return;
      currentAuditLogs = await res.json();
      if (!currentAuditLogs.length) {
        auditListEl.innerHTML = `<div class="p-3 rounded-xl bg-slate-50 border border-border text-center text-[11px] text-muted">No role changes recorded yet.</div>`;
        return;
      }
      auditListEl.innerHTML = currentAuditLogs.map(log => {
        const ts = log.created_at ? new Date(log.created_at).toLocaleString() : "";
        return `
          <div class="p-2.5 rounded-xl bg-slate-50 border border-border space-y-1">
            <div class="flex items-center justify-between gap-2">
              <span class="font-bold text-text truncate">${escapeHtml(log.affected_user_name || log.affected_user_email || "User")}</span>
              <span class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-blue-50 text-primary shrink-0">${escapeHtml(formatRole(log.previous_role))} → ${escapeHtml(formatRole(log.new_role))}</span>
            </div>
            <div class="text-[10px] text-muted">
              By ${escapeHtml(log.admin_name || "Admin")} • ${escapeHtml(ts)}
            </div>
          </div>
        `;
      }).join("");
    } catch (_) {}
  }

  function openEditRoleModal(userId) {
    const user = currentUsers.find(u => u.id === userId);
    if (!user) return;
    selectedUserForRole = user;
    pendingNewRole = null;

    if (editNameEl) editNameEl.textContent = user.full_name || "User";
    if (editEmailEl) editEmailEl.textContent = user.email || "";
    if (editCurrentBadge) {
      editCurrentBadge.textContent = formatRole(user.role);
      editCurrentBadge.className = `px-2 py-0.5 rounded-full text-[10px] font-bold capitalize ${roleBadgeClass(user.role)}`;
    }
    if (editSelect) {
      editSelect.value = user.role === "candidate" ? "recruiter" : "candidate";
    }
    if (editError) {
      editError.textContent = "";
      editError.classList.add("hidden");
    }
    if (editModal) editModal.classList.remove("hidden");
  }

  function closeEditRoleModal() {
    if (editModal) editModal.classList.add("hidden");
  }

  function closeConfirmRoleModal() {
    if (confirmModal) confirmModal.classList.add("hidden");
  }

  async function toggleUserStatus(userId, currentStatus, email) {
    const newStatus = currentStatus === "active" ? "suspended" : "active";
    if (!confirm(`Are you sure you want to change status of ${email} to ${newStatus}?`)) return;
    try {
      const res = await authFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ account_status: newStatus })
      });
      if (res.ok) {
        showToast(`Account status for ${email} updated to ${newStatus}.`, "success");
        await Promise.all([loadStats(), loadUsers()]);
      } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.detail || "Failed to update account status.", "error");
      }
    } catch (err) {
      showToast("Network error updating account status.", "error");
    }
  }

  // Table row delegated clicks (avoids inline onclick quoting bugs)
  if (tbody) {
    tbody.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-action]");
      if (!btn) return;
      const action = btn.dataset.action;
      const userId = btn.dataset.userId;
      if (action === "view-profile") {
        openViewProfileModal(userId);
      } else if (action === "edit-role") {
        openEditRoleModal(userId);
      } else if (action === "toggle-status") {
        toggleUserStatus(userId, btn.dataset.currentStatus, btn.dataset.userEmail);
      } else if (action === "copy-id") {
        if (navigator.clipboard && userId) {
          navigator.clipboard.writeText(userId).then(() => {
            showToast("User ID copied to clipboard.", "success");
          }).catch(() => {});
        }
      }
    });
  }

  // View Profile Modal close listeners
  if (profileCloseBtn) profileCloseBtn.addEventListener("click", closeViewProfileModal);
  if (profileDismissBtn) profileDismissBtn.addEventListener("click", closeViewProfileModal);

  // Role filter tab buttons
  if (roleTabsContainer) {
    roleTabsContainer.addEventListener("click", (e) => {
      const tab = e.target.closest("button[data-role-tab]");
      if (!tab) return;
      selectedRoleFilter = tab.dataset.roleTab || "all";
      roleTabsContainer.querySelectorAll("button[data-role-tab]").forEach(btn => {
        const active = btn.dataset.roleTab === selectedRoleFilter;
        btn.className = active
          ? "px-3 py-1.5 rounded-lg text-xs font-semibold bg-white text-primary shadow-xs transition-all"
          : "px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 hover:text-text transition-all";
      });
      loadUsers();
    });
  }

  // Search listeners
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      if (searchClearBtn) {
        searchClearBtn.classList.toggle("hidden", !searchInput.value.trim());
      }
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(loadUsers, 250);
    });
  }
  if (searchClearBtn && searchInput) {
    searchClearBtn.addEventListener("click", () => {
      searchInput.value = "";
      searchClearBtn.classList.add("hidden");
      loadUsers();
      searchInput.focus();
    });
  }
  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => Promise.all([loadStats(), loadUsers(), loadAuditLogs()]));
  }
  if (refreshAllBtn) {
    refreshAllBtn.addEventListener("click", async () => {
      await Promise.all([loadStats(), loadUsers(), loadAuditLogs()]);
      showToast("Directory data synchronized.", "success");
    });
  }
  if (exportAuditBtn) {
    exportAuditBtn.addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(currentAuditLogs, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "smarthire-role-audit-logs.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Role change audit log exported.", "success");
    });
  }

  // Edit Role Modal -> Confirmation Dialog -> API Call
  if (editCloseBtn) editCloseBtn.addEventListener("click", closeEditRoleModal);
  if (editCancelBtn) editCancelBtn.addEventListener("click", closeEditRoleModal);
  if (editContinueBtn) {
    editContinueBtn.addEventListener("click", () => {
      if (!selectedUserForRole || !editSelect) return;
      const newRole = editSelect.value;
      if (newRole === selectedUserForRole.role) {
        if (editError) {
          editError.textContent = `User is already assigned the ${formatRole(newRole)} role. Please choose a different role.`;
          editError.classList.remove("hidden");
        }
        return;
      }
      pendingNewRole = newRole;
      if (confirmSummary) {
        confirmSummary.innerHTML = `Are you sure you want to change <strong>${escapeHtml(selectedUserForRole.full_name || "User")}</strong> (${escapeHtml(selectedUserForRole.email)}) from <strong>${escapeHtml(formatRole(selectedUserForRole.role))}</strong> to <strong>${escapeHtml(formatRole(newRole))}</strong>?`;
      }
      closeEditRoleModal();
      if (confirmModal) confirmModal.classList.remove("hidden");
    });
  }

  if (confirmBackBtn) {
    confirmBackBtn.addEventListener("click", () => {
      closeConfirmRoleModal();
      if (editModal) editModal.classList.remove("hidden");
    });
  }

  if (confirmSubmitBtn) {
    confirmSubmitBtn.addEventListener("click", async () => {
      if (!selectedUserForRole || !pendingNewRole) return;
      const originalText = confirmSubmitBtn.textContent;
      confirmSubmitBtn.disabled = true;
      confirmSubmitBtn.textContent = "Updating…";
      try {
        const res = await authFetch(`/api/v1/users/admin/users/${encodeURIComponent(selectedUserForRole.id)}/role`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ role: pendingNewRole })
        });
        if (res.ok) {
          const updated = await res.json();
          closeConfirmRoleModal();
          showToast(`Updated ${updated.full_name || updated.email} to ${formatRole(updated.role)}.`, "success");
          selectedUserForRole = null;
          pendingNewRole = null;
          await Promise.all([loadStats(), loadUsers(), loadAuditLogs()]);
        } else {
          const err = await res.json().catch(() => ({}));
          closeConfirmRoleModal();
          showToast(err.detail || "Failed to update user role.", "error");
        }
      } catch (err) {
        closeConfirmRoleModal();
        showToast("Network error while updating role.", "error");
      } finally {
        confirmSubmitBtn.disabled = false;
        confirmSubmitBtn.textContent = originalText;
      }
    });
  }

  // Initial load sequence
  (async () => {
    await loadCurrentAdmin();
    await Promise.all([loadStats(), loadUsers(), loadAuditLogs()]);
  })();
});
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


CANDIDATE_DASHBOARD_ANALYTICS_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  const loadingEl = document.getElementById("cd-analytics-loading");
  const errorEl = document.getElementById("cd-analytics-error");
  const errorText = document.getElementById("cd-analytics-error-text");
  const emptyEl = document.getElementById("cd-analytics-empty");
  const contentEl = document.getElementById("cd-analytics-content");
  if (!loadingEl || !emptyEl || !contentEl) return;

  let cdCharts = {};
  function destroyCd(k) {
    if (cdCharts[k]) { cdCharts[k].destroy(); cdCharts[k] = null; }
  }
  function ratingCls(r) {
    if (r === "Excellent") return "bg-emerald-50 text-emerald-700 border-emerald-200";
    if (r === "Good") return "bg-blue-50 text-primary border-blue-200";
    if (r === "Average") return "bg-amber-50 text-amber-700 border-amber-200";
    if (r === "Needs Improvement") return "bg-orange-50 text-orange-700 border-orange-200";
    return "bg-red-50 text-red-700 border-red-200";
  }

  async function fetchCandidateDashboardAnalytics() {
    loadingEl.classList.remove("hidden");
    errorEl.classList.add("hidden");
    emptyEl.classList.add("hidden");
    contentEl.classList.add("hidden");

    if (!token) {
      loadingEl.classList.add("hidden");
      emptyEl.classList.remove("hidden");
      return;
    }

    try {
      const resp = await fetch("/api/v1/interviews/analytics/candidate", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (!resp.ok) throw new Error(resp.status === 401 ? "Session expired. Please log in again." : `HTTP ${resp.status}`);
      const d = await resp.json();
      loadingEl.classList.add("hidden");

      const sum = d.summary || {};
      const wp = d.weighted_pillars || {};
      const comm = d.communication || {};
      const ca = d.communication_analysis || {};
      const cf = d.confidence_analysis || {};
      const cmp = d.comparison || {};
      const trend = d.score_trend || [];

      // Sync right-column Interview Progress card with REAL DB numbers
      const pSess = document.getElementById("cd-prog-sessions");
      const pAvg = document.getElementById("cd-prog-avg");
      const pStar = document.getElementById("cd-prog-star");
      const pStarBar = document.getElementById("cd-prog-star-bar");
      const pWpm = document.getElementById("cd-prog-wpm");
      const pWpmBar = document.getElementById("cd-prog-wpm-bar");
      if (pSess) pSess.textContent = sum.total_completed ?? 0;
      if (pAvg) pAvg.textContent = sum.total_completed > 0 ? Number(sum.average_score).toFixed(1) : "—";
      if (pStar) pStar.textContent = comm.average_star > 0 ? `${Math.round(comm.average_star)}%` : "—";
      if (pStarBar) pStarBar.style.width = `${Math.min(100, Math.round(comm.average_star || 0))}%`;
      if (pWpm) pWpm.textContent = comm.average_wpm > 0 ? `${Math.round(comm.average_wpm)} WPM` : "—";
      if (pWpmBar) pWpmBar.style.width = comm.average_wpm > 0 ? `${Math.min(100, Math.round((comm.average_wpm / 160) * 100))}%` : "0%";

      if (!sum.total_completed || sum.total_completed === 0) {
        emptyEl.classList.remove("hidden");
        return;
      }

      contentEl.classList.remove("hidden");
      const latestScore = trend.length > 0 ? Number(trend[trend.length - 1].overall_score) : Number(sum.average_score || 0);
      const rating = wp.performance_rating || sum.performance_rating || "Average";

      const badge = document.getElementById("cd-rating-badge");
      if (badge) {
        badge.textContent = rating;
        badge.className = `px-2.5 py-1 rounded-full text-[11px] font-bold border ${ratingCls(rating)}`;
        badge.classList.remove("hidden");
      }

      document.getElementById("cd-kpi-total").textContent = sum.total_completed;
      document.getElementById("cd-kpi-avg").textContent = `${Number(sum.average_score).toFixed(1)}/100`;
      document.getElementById("cd-kpi-best").textContent = `${Number(sum.best_score).toFixed(1)}/100`;
      document.getElementById("cd-kpi-latest").textContent = `${latestScore.toFixed(1)}/100`;

      const setP = (vId, bId, val) => {
        document.getElementById(vId).textContent = `${Number(val || 0).toFixed(1)}`;
        document.getElementById(bId).style.width = `${Math.min(100, Math.max(0, Math.round(Number(val || 0))))}%`;
      };
      setP("cd-kpi-comm", "cd-bar-comm", wp.communication_score);
      setP("cd-kpi-conf", "cd-bar-conf", wp.confidence_score);
      setP("cd-kpi-tech", "cd-bar-tech", wp.technical_relevance_score);
      setP("cd-kpi-prof", "cd-bar-prof", wp.professionalism_score);

      // Insights
      const strong = d.strongest_skills || [];
      const weak = d.weakest_skills || [];
      document.getElementById("cd-insight-strong").textContent = strong.length ? strong.join(", ") : "Balanced performance";
      document.getElementById("cd-insight-weak").textContent = weak.length ? weak.join(", ") : "No major gaps detected";
      if (trend.length >= 2) {
        const firstSc = Math.max(0.1, Number(trend[0].overall_score || 0));
        const pctDiff = (((latestScore - Number(trend[0].overall_score || 0)) / firstSc) * 100).toFixed(1);
        document.getElementById("cd-insight-delta").textContent = `Trend: ${Number(pctDiff) >= 0 ? "+" : ""}${pctDiff}% since first interview`;
      } else {
        document.getElementById("cd-insight-delta").textContent = "Complete another interview to measure % growth.";
      }
      if (cmp.has_previous) {
        const pO = Number((cmp.previous_avg || {}).overall || 0).toFixed(1);
        const lO = Number((cmp.latest || {}).overall || 0).toFixed(1);
        document.getElementById("cd-insight-prev-latest").textContent = `Previous avg: ${pO} vs Latest: ${lO}`;
      }
      const recsEl = document.getElementById("cd-insight-recs");
      const recs = d.recommendations || [];
      recsEl.innerHTML = recs.length
        ? recs.slice(0, 3).map(r => `<li>• ${r}</li>`).join("")
        : "<li>• Keep practicing with timed mock interviews.</li>";

      if (typeof Chart === "undefined") return;

      // 1. Overall Performance Trend (Line)
      destroyCd("trend");
      cdCharts.trend = new Chart(document.getElementById("cdTrendChart"), {
        type: "line",
        data: {
          labels: trend.map((p, i) => p.date || `Int ${i + 1}`),
          datasets: [{
            label: "Overall Score",
            data: trend.map(p => p.overall_score),
            borderColor: "#2563EB",
            backgroundColor: "rgba(37,99,235,0.12)",
            fill: true,
            tension: 0.35,
            pointRadius: 4,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 100 } } },
      });

      // 2. Skill Analysis (Radar)
      destroyCd("radar");
      cdCharts.radar = new Chart(document.getElementById("cdSkillRadarChart"), {
        type: "radar",
        data: {
          labels: ["Communication", "Confidence", "Tech Relevance", "Professionalism"],
          datasets: [{
            label: "Score",
            data: [wp.communication_score || 0, wp.confidence_score || 0, wp.technical_relevance_score || 0, wp.professionalism_score || 0],
            backgroundColor: "rgba(37,99,235,0.18)",
            borderColor: "#2563EB",
            borderWidth: 2,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { r: { beginAtZero: true, max: 100, ticks: { stepSize: 25 } } } },
      });

      // 3. Interview Score Comparison (Bar — highlight latest)
      destroyCd("cmp");
      const lastFew = trend.slice(-6);
      cdCharts.cmp = new Chart(document.getElementById("cdCompareChart"), {
        type: "bar",
        data: {
          labels: lastFew.map((p, i) => p.date ? p.date.slice(5) : `#${i + 1}`),
          datasets: [{
            label: "Score",
            data: lastFew.map(p => p.overall_score),
            backgroundColor: lastFew.map((_, i) => i === lastFew.length - 1 ? "#2563EB" : "#CBD5E1"),
            borderRadius: 5,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, max: 100 } } },
      });

      // 4. Communication Analysis (Bar)
      destroyCd("comm");
      cdCharts.comm = new Chart(document.getElementById("cdCommChart"), {
        type: "bar",
        data: {
          labels: ["Clarity", "Grammar", "Fillers", "Pace"],
          datasets: [{
            label: "Score",
            data: [ca.speech_clarity || 0, ca.grammar_quality || 0, ca.filler_control || 0, ca.speaking_pace || 0],
            backgroundColor: ["#2563EB", "#4F46E5", "#14B8A6", "#0EA5E9"],
            borderRadius: 5,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, max: 100 } } },
      });

      // 5. Confidence Analysis (Bar)
      destroyCd("conf");
      const cfLabels = ["Confidence", "Hesitation"];
      const cfVals = [cf.confidence_indicator || 0, cf.hesitation_control || 0];
      const cfCols = ["#6366F1", "#10B981"];
      if (cf.has_eye_contact_data && cf.eye_contact_consistency != null) {
        cfLabels.push("Eye-Contact");
        cfVals.push(cf.eye_contact_consistency);
        cfCols.push("#0EA5E9");
      }
      cdCharts.conf = new Chart(document.getElementById("cdConfChart"), {
        type: "bar",
        data: {
          labels: cfLabels,
          datasets: [{ label: "Score", data: cfVals, backgroundColor: cfCols, borderRadius: 5 }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, max: 100 } } },
      });
    } catch (err) {
      loadingEl.classList.add("hidden");
      errorText.textContent = `Unable to load performance analytics (${err.message}).`;
      errorEl.classList.remove("hidden");
    }
  }

  const retryBtn = document.getElementById("cd-analytics-retry-btn");
  if (retryBtn) retryBtn.onclick = () => fetchCandidateDashboardAnalytics();
  fetchCandidateDashboardAnalytics();
});
</script>
"""


JOB_RECOMMENDATIONS_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) return;

  const listEl = document.getElementById("recommended-jobs-list");
  const summaryEl = document.getElementById("jobs-profile-summary");
  const countBadge = document.getElementById("jobs-count-badge");
  const msgBanner = document.getElementById("jobs-msg-banner");
  const locInput = document.getElementById("job-filter-location");
  const salInput = document.getElementById("job-filter-salary");
  const expInput = document.getElementById("job-filter-exp");
  const typeSelect = document.getElementById("job-filter-type");
  const applyFilterBtn = document.getElementById("job-filter-apply-btn");

  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }

  function showMsg(text, isErr = false) {
    if (!msgBanner) return;
    msgBanner.textContent = text;
    msgBanner.className = "p-3 rounded-xl border text-xs font-medium " +
      (isErr ? "bg-red-50 border-red-200 text-red-700" : "bg-emerald-50 border-emerald-200 text-emerald-700");
    msgBanner.classList.remove("hidden");
    setTimeout(() => msgBanner.classList.add("hidden"), 4000);
  }

  function compatClass(score) {
    if (score >= 75) return "bg-emerald-50 text-emerald-700 border-emerald-200";
    if (score >= 50) return "bg-blue-50 text-primary border-blue-200";
    return "bg-amber-50 text-amber-800 border-amber-200";
  }

  async function loadRecommendations() {
    if (!listEl) return;
    const params = new URLSearchParams();
    if (locInput && locInput.value.trim()) params.set("location", locInput.value.trim());
    if (salInput && salInput.value) params.set("salary_min", salInput.value);
    if (expInput && expInput.value !== "") params.set("experience_max", expInput.value);
    if (typeSelect && typeSelect.value !== "all") params.set("job_type", typeSelect.value);

    listEl.innerHTML = `<div class="col-span-full py-6 text-center text-muted">Matching jobs against your resume…</div>`;
    try {
      const r = await fetch(`/api/v1/jobs/recommendations?${params.toString()}`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!r.ok) {
        listEl.innerHTML = `<div class="col-span-full py-6 text-center text-red-600">Unable to load recommended jobs.</div>`;
        return;
      }
      const data = await r.json();
      const cp = data.candidate_profile || {};
      const jobs = data.jobs || [];

      if (summaryEl) {
        summaryEl.textContent = `Domain: ${cp.preferred_domain || "General"} • Level: ${cp.experience_level || "Entry"} • ${(cp.skills || []).length} extracted skills`;
      }
      if (countBadge) countBadge.textContent = `${jobs.length} ${jobs.length === 1 ? "match" : "matches"}`;

      if (!jobs.length) {
        listEl.innerHTML = `<div class="col-span-full py-8 text-center text-muted">No active job postings match these filters yet. Recruiters can add postings via the Jobs API.</div>`;
        return;
      }

      listEl.innerHTML = jobs.map(j => {
        const salText = (j.salary_min || j.salary_max) ? `$${(j.salary_min||0).toLocaleString()} – $${(j.salary_max||0).toLocaleString()}` : "Salary not listed";
        const matchHtml = (j.matching_skills || []).map(s => `<span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-semibold">${esc(s)}</span>`).join("");
        const missHtml = (j.missing_skills || []).map(s => `<span class="px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200 text-[10px] font-semibold">${esc(s)}</span>`).join("");
        return `
          <div class="p-4 rounded-xl bg-slate-50/70 border border-border flex flex-col justify-between gap-3">
            <div class="space-y-2">
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0">
                  <h3 class="text-sm font-bold text-text truncate">${esc(j.title)}</h3>
                  <p class="text-[11px] text-muted">${esc(j.company)} • ${esc(j.location)} • ${esc(j.job_type)}</p>
                </div>
                <span class="px-2.5 py-1 rounded-full text-[11px] font-extrabold border shrink-0 ${compatClass(j.compatibility_score)}">${j.compatibility_score}% Match</span>
              </div>
              <div class="text-[11px] text-slate-600">${esc(salText)} • Exp: ${j.experience_min_years}–${j.experience_max_years} yrs • ${esc(j.education_required)}</div>
              ${matchHtml ? `<div><span class="text-[10px] font-bold uppercase text-emerald-700 block mb-1">Matching Skills</span><div class="flex flex-wrap gap-1">${matchHtml}</div></div>` : ""}
              ${missHtml ? `<div><span class="text-[10px] font-bold uppercase text-red-700 block mb-1">Missing Skills</span><div class="flex flex-wrap gap-1">${missHtml}</div></div>` : ""}
            </div>
            <div class="flex items-center justify-end gap-2 pt-2 border-t border-border">
              <button type="button" data-job-action="${j.is_saved ? "unsave" : "save"}" data-job-id="${esc(j.id)}" class="px-3 py-1.5 rounded-lg border border-border bg-white text-slate-700 text-[11px] font-semibold hover:bg-slate-100">
                ${j.is_saved ? "Saved ✓" : "Save Job"}
              </button>
              <button type="button" data-job-action="apply" data-job-id="${esc(j.id)}" ${j.has_applied ? "disabled" : ""} class="px-3 py-1.5 rounded-lg text-[11px] font-semibold ${j.has_applied ? "bg-emerald-100 text-emerald-700 cursor-default" : "bg-primary text-white hover:bg-primary-hover"}">
                ${j.has_applied ? "Applied ✓" : "Apply Now"}
              </button>
            </div>
          </div>
        `;
      }).join("");

      listEl.querySelectorAll("button[data-job-action]").forEach(btn => {
        btn.onclick = async () => {
          const act = btn.dataset.jobAction;
          const jid = btn.dataset.jobId;
          if (act === "save") {
            const sr = await fetch(`/api/v1/jobs/${encodeURIComponent(jid)}/save`, { method: "POST", headers: { "Authorization": `Bearer ${token}` } });
            if (sr.ok) { showMsg("Job saved to your list."); loadRecommendations(); }
          } else if (act === "unsave") {
            const ur = await fetch(`/api/v1/jobs/${encodeURIComponent(jid)}/save`, { method: "DELETE", headers: { "Authorization": `Bearer ${token}` } });
            if (ur.ok) { showMsg("Removed from saved jobs."); loadRecommendations(); }
          } else if (act === "apply") {
            const ar = await fetch(`/api/v1/jobs/${encodeURIComponent(jid)}/apply`, { method: "POST", headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify({}) });
            if (ar.ok) { showMsg("Application submitted successfully!"); loadRecommendations(); }
            else { const e = await ar.json().catch(() => ({})); showMsg(e.detail || "Could not apply.", true); }
          }
        };
      });
    } catch (err) {
      listEl.innerHTML = `<div class="col-span-full py-6 text-center text-red-600">Network error loading jobs.</div>`;
    }
  }

  if (applyFilterBtn) applyFilterBtn.onclick = loadRecommendations;
  loadRecommendations();
});
</script>
"""


@router.get("/candidate-dashboard", response_class=HTMLResponse, summary="Candidate Dashboard")
def serve_candidate_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_candidate_dashboard", extra_script=DASHBOARD_SCRIPT + CANDIDATE_DASHBOARD_SCRIPT + CANDIDATE_DASHBOARD_ANALYTICS_SCRIPT + JOB_RECOMMENDATIONS_SCRIPT))


RECRUITER_PIPELINE_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  const boardEl = document.getElementById("rp-kanban-board");
  if (!boardEl || !token) return;

  const totalBadge = document.getElementById("rp-total-badge");
  const searchInput = document.getElementById("rp-search-input");
  const stageFilter = document.getElementById("rp-stage-filter");
  const jobFilter = document.getElementById("rp-job-filter");
  const refreshBtn = document.getElementById("rp-refresh-btn");
  const toastEl = document.getElementById("rp-toast");

  const modal = document.getElementById("rp-history-modal");
  const modalTitle = document.getElementById("rp-modal-title");
  const modalSub = document.getElementById("rp-modal-subtitle");
  const modalClose = document.getElementById("rp-modal-close");
  const noteInput = document.getElementById("rp-note-input");
  const noteSaveBtn = document.getElementById("rp-note-save-btn");
  const histList = document.getElementById("rp-history-list");

  let activeAppId = null;
  let searchTimer = null;

  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }

  function showToast(msg, isErr = false) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.className = "p-3 rounded-xl border text-xs font-medium " +
      (isErr ? "bg-red-50 border-red-200 text-red-700" : "bg-emerald-50 border-emerald-200 text-emerald-700");
    toastEl.classList.remove("hidden");
    setTimeout(() => toastEl.classList.add("hidden"), 4500);
  }

  const STAGE_COLORS = {
    "Applied": "border-slate-300 bg-slate-50",
    "Resume Screening": "border-blue-200 bg-blue-50/50",
    "Shortlisted": "border-indigo-200 bg-indigo-50/50",
    "Assessment Pending": "border-amber-200 bg-amber-50/50",
    "Interview Scheduled": "border-cyan-200 bg-cyan-50/50",
    "Interview Completed": "border-purple-200 bg-purple-50/50",
    "Selected": "border-emerald-200 bg-emerald-50/60",
    "Rejected": "border-red-200 bg-red-50/50",
  };

  async function moveStage(appId, newStage) {
    try {
      const res = await fetch(`/api/v1/jobs/pipeline/${encodeURIComponent(appId)}/stage`, {
        method: "PATCH",
        headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ new_stage: newStage }),
      });
      if (!res.ok) {
        const e = await res.json().catch(() => ({}));
        showToast(e.detail || "Invalid stage transition.", true);
        return;
      }
      showToast(`Candidate moved to '${newStage}'.`);
      loadPipeline();
    } catch (e) {
      showToast("Network error moving stage: " + e.message, true);
    }
  }

  function renderHistoryItems(history) {
    if (!histList) return;
    if (!history || !history.length) {
      histList.innerHTML = `<div class="p-3 rounded-xl bg-slate-50 border border-border text-muted text-center">No status history recorded yet.</div>`;
      return;
    }
    histList.innerHTML = history.map(h => {
      const ts = h.changed_at ? new Date(h.changed_at).toLocaleString() : "";
      const transition = h.previous_stage && h.previous_stage !== h.new_stage
        ? `${esc(h.previous_stage)} → ${esc(h.new_stage)}`
        : `${esc(h.new_stage)}`;
      return `
        <div class="p-3 rounded-xl bg-slate-50 border border-border space-y-1">
          <div class="flex items-center justify-between gap-2">
            <span class="font-bold text-primary">${transition}</span>
            <span class="text-[10px] text-muted">${esc(ts)}</span>
          </div>
          <div class="text-[10px] text-slate-600 font-medium">By: ${esc(h.recruiter_name || "System")}</div>
          ${h.note ? `<p class="text-[11px] text-text leading-snug">${esc(h.note)}</p>` : ""}
        </div>
      `;
    }).join("");
  }

  async function openHistoryModal(appId) {
    activeAppId = appId;
    if (!modal) return;
    modal.classList.remove("hidden");
    if (noteInput) noteInput.value = "";
    if (histList) histList.innerHTML = `<div class="py-4 text-center text-muted">Loading history…</div>`;
    const r = await fetch(`/api/v1/jobs/pipeline/${encodeURIComponent(appId)}/history`, {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (!r.ok) return;
    const d = await r.json();
    if (modalTitle) modalTitle.textContent = d.candidate_name || "Candidate History";
    if (modalSub) modalSub.textContent = `${d.job_title || ""} • Stage: ${d.current_stage || ""}`;
    renderHistoryItems(d.history || []);
  }

  if (modalClose && modal) modalClose.onclick = () => modal.classList.add("hidden");
  if (noteSaveBtn) {
    noteSaveBtn.onclick = async () => {
      if (!activeAppId || !noteInput || !noteInput.value.trim()) return;
      const r = await fetch(`/api/v1/jobs/pipeline/${encodeURIComponent(activeAppId)}/notes`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ note: noteInput.value.trim() }),
      });
      if (!r.ok) { showToast("Failed to save internal note.", true); return; }
      const d = await r.json();
      noteInput.value = "";
      renderHistoryItems(d.history || []);
      showToast("Internal note saved.");
      loadPipeline();
    };
  }

  async function loadPipeline() {
    const params = new URLSearchParams();
    if (searchInput && searchInput.value.trim()) params.set("search", searchInput.value.trim());
    if (stageFilter && stageFilter.value !== "all") params.set("stage", stageFilter.value);
    if (jobFilter && jobFilter.value) params.set("job_id", jobFilter.value);

    try {
      const res = await fetch(`/api/v1/jobs/pipeline?${params.toString()}`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!res.ok) {
        const e = await res.json().catch(() => ({}));
        boardEl.innerHTML = `<div class="w-full py-8 text-center text-xs text-red-600">${esc(e.detail || "Unable to load pipeline.")}</div>`;
        return;
      }
      const data = await res.json();
      if (totalBadge) totalBadge.textContent = `${data.total_applications || 0} applications`;

      // Populate job filter once/preserving selection
      if (jobFilter && Array.isArray(data.jobs_filter)) {
        const prev = jobFilter.value;
        jobFilter.innerHTML = `<option value="">All Job Postings</option>` +
          data.jobs_filter.map(j => `<option value="${esc(j.id)}">${esc(j.label)}</option>`).join("");
        jobFilter.value = prev;
      }

      const stages = data.stages || [];
      boardEl.innerHTML = stages.map(col => {
        const colCls = STAGE_COLORS[col.stage] || "border-border bg-slate-50";
        const cardsHtml = (col.candidates || []).map(c => {
          const dt = c.applied_at ? new Date(c.applied_at).toLocaleDateString() : "—";
          const nextOpts = (c.allowed_next_stages || []).map(st => `<option value="${esc(st)}">${esc(st)}</option>`).join("");
          return `
            <div draggable="true" data-drag-app-id="${esc(c.application_id)}" class="p-3 rounded-xl bg-white border border-border shadow-xs space-y-2 cursor-grab active:cursor-grabbing">
              <div>
                <div class="font-bold text-text text-xs truncate">${esc(c.candidate_name)}</div>
                <div class="text-[11px] text-primary font-medium truncate">${esc(c.job_title)}</div>
                <div class="text-[10px] text-muted mt-0.5">Applied: ${esc(dt)} • ${c.compatibility_score || 0}% match</div>
              </div>
              ${nextOpts ? `
                <select data-move-app-id="${esc(c.application_id)}" class="w-full px-2 py-1 rounded-lg border border-border bg-slate-50 text-[10px] font-semibold text-slate-700">
                  <option value="">Move to stage…</option>
                  ${nextOpts}
                </select>
              ` : `<div class="text-[10px] text-muted italic">Terminal stage</div>`}
              <button type="button" data-hist-app-id="${esc(c.application_id)}" class="w-full py-1 rounded-lg border border-border bg-slate-50 hover:bg-slate-100 text-[10px] font-semibold text-slate-700">
                Notes &amp; History (${c.history_count || 0})
              </button>
            </div>
          `;
        }).join("") || `<div class="py-6 text-center text-[10px] text-muted italic">No candidates</div>`;

        return `
          <div data-drop-stage="${esc(col.stage)}" class="w-60 shrink-0 rounded-2xl border p-3 space-y-2.5 ${colCls}">
            <div class="flex items-center justify-between gap-2 pb-1.5 border-b border-black/5">
              <span class="text-xs font-bold text-text truncate">${esc(col.stage)}</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-white text-slate-700 border border-border">${col.count}</span>
            </div>
            <div class="space-y-2">${cardsHtml}</div>
          </div>
        `;
      }).join("");

      // Stage dropdown handlers
      boardEl.querySelectorAll("select[data-move-app-id]").forEach(sel => {
        sel.onchange = () => { if (sel.value) moveStage(sel.dataset.moveAppId, sel.value); };
      });
      // History modal buttons
      boardEl.querySelectorAll("button[data-hist-app-id]").forEach(btn => {
        btn.onclick = () => openHistoryModal(btn.dataset.histAppId);
      });
      // HTML5 Drag & Drop across Kanban columns
      boardEl.querySelectorAll("[data-drag-app-id]").forEach(card => {
        card.addEventListener("dragstart", (e) => {
          e.dataTransfer.setData("text/plain", card.dataset.dragAppId);
        });
      });
      boardEl.querySelectorAll("[data-drop-stage]").forEach(col => {
        col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("ring-2", "ring-primary/40"); });
        col.addEventListener("dragleave", () => col.classList.remove("ring-2", "ring-primary/40"));
        col.addEventListener("drop", (e) => {
          e.preventDefault();
          col.classList.remove("ring-2", "ring-primary/40");
          const appId = e.dataTransfer.getData("text/plain");
          if (appId) moveStage(appId, col.dataset.dropStage);
        });
      });
    } catch (e) {
      boardEl.innerHTML = `<div class="w-full py-8 text-center text-xs text-red-600">Network error loading pipeline.</div>`;
    }
  }

  if (searchInput) searchInput.addEventListener("input", () => { if (searchTimer) clearTimeout(searchTimer); searchTimer = setTimeout(loadPipeline, 250); });
  if (stageFilter) stageFilter.addEventListener("change", loadPipeline);
  if (jobFilter) jobFilter.addEventListener("change", loadPipeline);
  if (refreshBtn) refreshBtn.addEventListener("click", loadPipeline);
  loadPipeline();
});
</script>
"""


@router.get("/recruiter-dashboard", response_class=HTMLResponse, summary="Recruiter Dashboard")
def serve_recruiter_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_recruiter_dashboard", extra_script=DASHBOARD_SCRIPT + RECRUITER_DASHBOARD_SCRIPT + RECRUITER_PIPELINE_SCRIPT))


@router.get("/admin-dashboard", response_class=HTMLResponse, summary="Admin Governance Dashboard")
def serve_admin_dashboard():
    return HTMLResponse(load_stitch_page("smarthire_ai_admin_dashboard", extra_script=DASHBOARD_SCRIPT + ADMIN_DASHBOARD_SCRIPT + ADMIN_CREATE_USER_SCRIPT))


ADMIN_CREATE_USER_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token") || localStorage.getItem("smarthire_access_token");
  const openBtn = document.getElementById("admin-create-user-open-btn");
  const modal = document.getElementById("create-user-modal");
  const closeBtn = document.getElementById("create-user-close-btn");
  const cancelBtn = document.getElementById("create-user-cancel-btn");
  const form = document.getElementById("create-user-form");
  const errEl = document.getElementById("create-user-error");
  const submitBtn = document.getElementById("create-user-submit-btn");
  if (!openBtn || !modal || !form || !token) return;

  const hide = () => { modal.classList.add("hidden"); if (errEl) errEl.classList.add("hidden"); };
  const show = () => { modal.classList.remove("hidden"); if (errEl) errEl.classList.add("hidden"); };

  openBtn.addEventListener("click", show);
  if (closeBtn) closeBtn.addEventListener("click", hide);
  if (cancelBtn) cancelBtn.addEventListener("click", hide);

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (errEl) errEl.classList.add("hidden");
    const password = document.getElementById("cu-password").value;
    const confirmPassword = document.getElementById("cu-confirm-password").value;
    if (password !== confirmPassword) {
      if (errEl) { errEl.textContent = "Passwords do not match."; errEl.classList.remove("hidden"); }
      return;
    }
    submitBtn.disabled = true;
    submitBtn.textContent = "Creating…";
    try {
      const resp = await fetch("/api/v1/users/admin/users", {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: document.getElementById("cu-name").value.trim(),
          email: document.getElementById("cu-email").value.trim(),
          role: document.getElementById("cu-role").value,
          account_status: document.getElementById("cu-status").value,
          password: password,
          confirm_password: confirmPassword,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        if (errEl) { errEl.textContent = data.detail || "Failed to create user."; errEl.classList.remove("hidden"); }
        return;
      }
      form.reset();
      hide();
      const refreshBtn = document.getElementById("admin-refresh-users");
      if (refreshBtn) refreshBtn.click();
      const toast = document.getElementById("admin-toast");
      if (toast) {
        toast.textContent = `User ${data.user?.email || ""} created successfully.`;
        toast.className = "fixed bottom-6 right-6 z-50 max-w-sm px-4 py-3 rounded-xl border shadow-lg text-xs font-semibold bg-emerald-50 border-emerald-200 text-emerald-800";
        setTimeout(() => toast.classList.add("hidden"), 4000);
      }
    } catch (err) {
      if (errEl) { errEl.textContent = "Network error: " + err.message; errEl.classList.remove("hidden"); }
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Create Account";
    }
  });
});
</script>
"""


ADMIN_USER_DETAIL_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token") || localStorage.getItem("smarthire_access_token");
  if (!token) { window.location.href = "/login"; return; }
  const params = new URLSearchParams(window.location.search);
  const userId = params.get("id");
  const toastEl = document.getElementById("aud-toast");
  if (!userId) {
    if (toastEl) {
      toastEl.textContent = "Missing user ID in URL. Returning to Admin Dashboard.";
      toastEl.className = "p-3.5 rounded-xl border text-xs font-semibold bg-red-50 border-red-200 text-red-700";
    }
    return;
  }

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));

  let currentData = null;
  let lastResetToken = null;

  function showMsg(msg, isErr) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.className = "p-3.5 rounded-xl border text-xs font-semibold " + (
      isErr ? "bg-red-50 border-red-200 text-red-700" : "bg-emerald-50 border-emerald-200 text-emerald-800"
    );
  }

  async function apiFetch(url, opts = {}) {
    const headers = Object.assign({ "Authorization": `Bearer ${token}` }, opts.headers || {});
    return fetch(url, Object.assign({}, opts, { headers }));
  }

  function renderProfile(data) {
    currentData = data;
    const u = data.user;
    const c = data.counts || {};
    document.getElementById("aud-avatar").textContent = (u.full_name || u.email || "U").slice(0, 2).toUpperCase();
    document.getElementById("aud-name").textContent = u.full_name || "User";
    document.getElementById("aud-email").textContent = u.email || "";
    document.getElementById("aud-user-id").textContent = u.id;
    document.getElementById("aud-created-at").textContent = u.created_at ? new Date(u.created_at).toLocaleString() : "—";
    document.getElementById("aud-last-login").textContent = u.last_login_at ? new Date(u.last_login_at).toLocaleString() : "Never";

    const roleBadge = document.getElementById("aud-role-badge");
    roleBadge.textContent = (u.role || "").toUpperCase();
    roleBadge.className = "px-2.5 py-0.5 rounded-full text-[11px] font-bold " + (
      u.role === "admin" ? "bg-slate-900 text-white" :
      u.role === "recruiter" ? "bg-purple-50 text-purple-700 border border-purple-200" :
      "bg-blue-50 text-primary border border-blue-200"
    );

    const isActive = u.account_status === "active";
    const statusBadge = document.getElementById("aud-status-badge");
    statusBadge.textContent = (u.account_status || "").toUpperCase();
    statusBadge.className = "px-2.5 py-0.5 rounded-full text-[11px] font-bold " + (
      isActive ? "bg-emerald-50 text-emerald-700 border border-emerald-200" :
      "bg-red-50 text-red-700 border border-red-200"
    );
    document.getElementById("aud-toggle-status-btn").textContent = isActive ? "Deactivate Account" : "Activate Account";

    document.getElementById("aud-cnt-sessions").textContent = c.sessions || 0;
    document.getElementById("aud-cnt-resumes").textContent = c.resumes || 0;
    document.getElementById("aud-cnt-interviews").textContent = c.interviews || 0;
    document.getElementById("aud-cnt-applications").textContent = c.applications || 0;
    document.getElementById("aud-cnt-audit").textContent = (c.role_changes || 0) + (c.admin_actions || 0);

    document.getElementById("aud-inp-name").value = u.full_name || "";
    document.getElementById("aud-inp-email").value = u.email || "";
    document.getElementById("aud-inp-phone").value = u.phone_number || "";
    document.getElementById("aud-role-select").value = u.role || "candidate";

    const candBox = document.getElementById("aud-candidate-fields");
    const recBox = document.getElementById("aud-recruiter-fields");
    if (u.role === "candidate") {
      candBox.classList.remove("hidden"); recBox.classList.add("hidden");
      document.getElementById("aud-inp-headline").value = u.headline || "";
    } else if (u.role === "recruiter") {
      recBox.classList.remove("hidden"); candBox.classList.add("hidden");
      document.getElementById("aud-inp-company").value = u.company_name || "";
      document.getElementById("aud-inp-designation").value = u.designation || "";
    } else {
      candBox.classList.add("hidden"); recBox.classList.add("hidden");
    }

    const tl = data.activity_timeline || [];
    const tlEl = document.getElementById("aud-timeline");
    if (!tl.length) {
      tlEl.innerHTML = `<p class="py-6 text-center text-muted">No activity recorded for this user yet.</p>`;
    } else {
      tlEl.innerHTML = tl.map(item => `
        <div class="p-3 rounded-xl border border-border bg-slate-50/70 flex items-start justify-between gap-3">
          <div>
            <div class="font-bold text-text">${esc(item.title)}</div>
            <div class="text-[11px] text-muted mt-0.5">${esc(item.detail)}</div>
          </div>
          <span class="text-[10px] text-muted whitespace-nowrap">${item.timestamp ? esc(new Date(item.timestamp).toLocaleString()) : "—"}</span>
        </div>
      `).join("");
    }
  }

  async function loadUser() {
    const resp = await apiFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}/activity`);
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      showMsg(err.detail || "Unable to load user profile (Admin access required).", true);
      return;
    }
    renderProfile(await resp.json());
  }

  document.getElementById("aud-edit-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      full_name: document.getElementById("aud-inp-name").value.trim(),
      email: document.getElementById("aud-inp-email").value.trim(),
      phone_number: document.getElementById("aud-inp-phone").value.trim() || null,
    };
    if (currentData?.user?.role === "candidate") {
      payload.headline = document.getElementById("aud-inp-headline").value.trim();
    } else if (currentData?.user?.role === "recruiter") {
      payload.company_name = document.getElementById("aud-inp-company").value.trim();
      payload.designation = document.getElementById("aud-inp-designation").value.trim();
    }
    const resp = await apiFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) { showMsg(data.detail || "Failed to update profile.", true); return; }
    showMsg("User profile updated and audit-logged.", false);
    await loadUser();
  });

  document.getElementById("aud-role-save-btn").addEventListener("click", async () => {
    const newRole = document.getElementById("aud-role-select").value;
    if (!confirm(`Change this user's role to ${newRole.toUpperCase()}? Active sessions will be revoked.`)) return;
    const resp = await apiFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}/role`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: newRole }),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) { showMsg(data.detail || "Role change failed.", true); return; }
    showMsg(`Role updated to ${newRole.toUpperCase()}.`, false);
    await loadUser();
  });

  document.getElementById("aud-toggle-status-btn").addEventListener("click", async () => {
    if (!currentData) return;
    const next = currentData.user.account_status === "active" ? "inactive" : "active";
    if (!confirm(`Set account status to ${next.toUpperCase()}?`)) return;
    const resp = await apiFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ account_status: next }),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) { showMsg(data.detail || "Status update failed.", true); return; }
    showMsg(`Account status changed to ${next.toUpperCase()}.`, false);
    await loadUser();
  });

  document.getElementById("aud-reset-pw-btn").addEventListener("click", async () => {
    if (!confirm("Generate a one-time password reset token and revoke active sessions for this user?")) return;
    const resp = await apiFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}/password-reset`, {
      method: "POST",
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) { showMsg(data.detail || "Unable to initiate password reset.", true); return; }
    lastResetToken = data.reset_token;
    document.getElementById("aud-reset-token-display").textContent = lastResetToken;
    document.getElementById("aud-reset-box").classList.remove("hidden");
    showMsg("One-time reset token generated (30 min expiry). Active sessions revoked.", false);
    await loadUser();
  });

  document.getElementById("aud-reset-close").addEventListener("click", () => {
    document.getElementById("aud-reset-box").classList.add("hidden");
  });

  document.getElementById("aud-complete-reset-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!lastResetToken) { showMsg("Generate a reset token first.", true); return; }
    const resp = await apiFetch(`/api/v1/users/admin/users/${encodeURIComponent(userId)}/complete-password-reset`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: lastResetToken,
        new_password: document.getElementById("aud-new-pw").value,
        confirm_password: document.getElementById("aud-confirm-pw").value,
      }),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) { showMsg(data.detail || "Password reset failed.", true); return; }
    document.getElementById("aud-reset-box").classList.add("hidden");
    document.getElementById("aud-complete-reset-form").reset();
    lastResetToken = null;
    showMsg("Password reset completed securely.", false);
    await loadUser();
  });

  loadUser();
});
</script>
"""


@router.get("/admin-user-detail", response_class=HTMLResponse, summary="Admin User Profile & Activity Page")
def serve_admin_user_detail():
    return HTMLResponse(load_stitch_page("smarthire_ai_admin_user_detail", extra_script=ADMIN_USER_DETAIL_SCRIPT))


ADMIN_ANALYTICS_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token") || localStorage.getItem("smarthire_access_token");
  if (!token) { window.location.href = "/login"; return; }

  const errEl = document.getElementById("pa-error");
  const startInp = document.getElementById("pa-start-date");
  const endInp = document.getElementById("pa-end-date");
  const granSel = document.getElementById("pa-granularity");
  const applyBtn = document.getElementById("pa-apply-btn");
  const csvBtn = document.getElementById("pa-export-csv");
  const pdfBtn = document.getElementById("pa-export-pdf");
  const metaEl = document.getElementById("pa-meta");

  const charts = {};

  function showError(msg) {
    if (!errEl) return;
    errEl.textContent = msg;
    errEl.classList.remove("hidden");
  }
  function hideError() {
    if (errEl) errEl.classList.add("hidden");
  }

  function setPresetDays(days) {
    const end = new Date();
    const start = new Date();
    start.setDate(end.getDate() - (days - 1));
    startInp.value = start.toISOString().slice(0, 10);
    endInp.value = end.toISOString().slice(0, 10);
    if (days >= 180) granSel.value = "monthly";
    else if (days >= 60) granSel.value = "weekly";
    else granSel.value = "daily";
  }

  function badgeChange(elId, item) {
    const el = document.getElementById(elId);
    if (!el || !item) return;
    if (item.change_pct === null || item.change_pct === undefined) {
      el.textContent = "N/A";
      el.className = "text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-500";
      el.title = `Current: ${item.current}, Previous: ${item.previous} (no prior baseline)`;
      return;
    }
    const sign = item.change_pct > 0 ? "+" : "";
    el.textContent = `${sign}${item.change_pct}%`;
    el.title = `Current: ${item.current} vs Previous: ${item.previous}`;
    el.className = "text-[10px] font-bold px-1.5 py-0.5 rounded " + (
      item.change_pct > 0 ? "bg-emerald-50 text-emerald-700" :
      item.change_pct < 0 ? "bg-red-50 text-red-700" :
      "bg-slate-100 text-slate-600"
    );
  }

  function upsertChart(id, config) {
    const canvas = document.getElementById(id);
    if (!canvas || typeof Chart === "undefined") return;
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart(canvas.getContext("2d"), config);
  }

  function buildQuery() {
    const p = new URLSearchParams();
    if (startInp.value) p.set("start_date", startInp.value);
    if (endInp.value) p.set("end_date", endInp.value);
    p.set("granularity", granSel.value || "daily");
    return p.toString();
  }

  async function loadAnalytics() {
    hideError();
    try {
      const resp = await fetch(`/api/v1/admin/analytics?${buildQuery()}`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!resp.ok) {
        const d = await resp.json().catch(() => ({}));
        showError(d.detail || "Unable to load platform analytics (Admin access required).");
        return;
      }
      const data = await resp.json();
      const k = data.kpis || {};
      const pc = data.period_changes || {};
      const t = data.trends || {};
      const dist = data.role_distribution || {};

      document.getElementById("kpi-total-users").textContent = (k.total_users ?? 0).toLocaleString();
      document.getElementById("kpi-candidates").textContent = (k.total_candidates ?? 0).toLocaleString();
      document.getElementById("kpi-recruiters").textContent = (k.total_recruiters ?? 0).toLocaleString();
      document.getElementById("kpi-admins").textContent = (k.total_admins ?? 0).toLocaleString();
      document.getElementById("kpi-active-users").textContent = (k.active_users ?? 0).toLocaleString();
      document.getElementById("kpi-new-reg").textContent = (k.new_registrations ?? 0).toLocaleString();
      document.getElementById("kpi-total-jobs").textContent = (k.total_job_postings ?? 0).toLocaleString();
      document.getElementById("kpi-active-jobs").textContent = (k.active_job_postings ?? 0).toLocaleString();
      document.getElementById("kpi-total-apps").textContent = (k.total_applications ?? 0).toLocaleString();
      document.getElementById("kpi-mock-iv").textContent = (k.total_completed_mock_interviews ?? 0).toLocaleString();
      document.getElementById("kpi-rec-iv").textContent = (k.total_completed_recruiter_interviews ?? 0).toLocaleString();

      badgeChange("chg-new-reg", pc.registrations);
      badgeChange("chg-jobs", pc.job_postings);
      badgeChange("chg-apps", pc.applications);
      badgeChange("chg-mock-iv", pc.completed_mock_interviews);
      badgeChange("chg-rec-iv", pc.completed_recruiter_interviews);

      const commonOpts = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: true, position: "bottom" } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
      };

      upsertChart("chart-registrations", {
        type: "line",
        data: {
          labels: t.labels || [],
          datasets: [{
            label: "New Registrations",
            data: t.user_registrations || [],
            borderColor: "#2563EB",
            backgroundColor: "rgba(37,99,235,0.12)",
            fill: true,
            tension: 0.3,
          }],
        },
        options: commonOpts,
      });

      upsertChart("chart-distribution", {
        type: "doughnut",
        data: {
          labels: ["Candidates", "Recruiters", "Admins"],
          datasets: [{
            data: [dist.candidates || 0, dist.recruiters || 0, dist.admins || 0],
            backgroundColor: ["#2563EB", "#7C3AED", "#0F172A"],
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } },
      });

      upsertChart("chart-jobs", {
        type: "bar",
        data: {
          labels: t.labels || [],
          datasets: [{
            label: "Job Postings",
            data: t.job_postings || [],
            backgroundColor: "#059669",
            borderRadius: 6,
          }],
        },
        options: commonOpts,
      });

      upsertChart("chart-applications", {
        type: "line",
        data: {
          labels: t.labels || [],
          datasets: [{
            label: "Applications",
            data: t.applications || [],
            borderColor: "#4F46E5",
            backgroundColor: "rgba(79,70,229,0.12)",
            fill: true,
            tension: 0.3,
          }],
        },
        options: commonOpts,
      });

      upsertChart("chart-interviews", {
        type: "line",
        data: {
          labels: t.labels || [],
          datasets: [
            { label: "Mock Interviews", data: t.mock_interviews_completed || [], borderColor: "#2563EB", tension: 0.3 },
            { label: "Recruiter Interviews", data: t.recruiter_interviews_completed || [], borderColor: "#9333EA", tension: 0.3 },
          ],
        },
        options: commonOpts,
      });

      upsertChart("chart-activity", {
        type: "line",
        data: {
          labels: t.labels || [],
          datasets: [{
            label: "Login Sessions",
            data: t.user_activity || [],
            borderColor: "#0EA5E9",
            backgroundColor: "rgba(14,165,233,0.12)",
            fill: true,
            tension: 0.3,
          }],
        },
        options: commonOpts,
      });

      const flt = data.filters || {};
      if (metaEl) {
        metaEl.textContent = `Showing ${flt.start_date} to ${flt.end_date} (${flt.granularity}) compared against ${flt.previous_start_date} to ${flt.previous_end_date}. Generated from live database.`;
      }
    } catch (err) {
      showError("Network error loading analytics: " + err.message);
    }
  }

  async function downloadReport(kind) {
    const ext = kind === "pdf" ? "pdf" : "csv";
    const resp = await fetch(`/api/v1/admin/analytics/export-${ext}?${buildQuery()}`, {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (!resp.ok) { showError("Failed to export " + ext.toUpperCase() + " report."); return; }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `SmartHire_Platform_Analytics_${startInp.value}_to_${endInp.value}.${ext}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  document.querySelectorAll("[data-pa-preset]").forEach(btn => {
    btn.addEventListener("click", () => {
      setPresetDays(Number(btn.getAttribute("data-pa-preset")));
      loadAnalytics();
    });
  });
  applyBtn.addEventListener("click", loadAnalytics);
  granSel.addEventListener("change", loadAnalytics);
  csvBtn.addEventListener("click", () => downloadReport("csv"));
  pdfBtn.addEventListener("click", () => downloadReport("pdf"));

  setPresetDays(30);
  loadAnalytics();
});
</script>
"""


@router.get("/admin-analytics", response_class=HTMLResponse, summary="Admin Platform Analytics Dashboard")
def serve_admin_analytics():
    return HTMLResponse(load_stitch_page("smarthire_ai_admin_analytics", extra_script=ADMIN_ANALYTICS_SCRIPT))


RESUME_IMPROVEMENT_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  if (!token) return;

  const genBtn = document.getElementById("btn-generate-improvements");
  const dlBtn = document.getElementById("btn-download-improved-pdf");
  const roleSelect = document.getElementById("assistant-role-select");
  const bodyEl = document.getElementById("assistant-body");
  const statusEl = document.getElementById("assistant-status-msg");
  const errEl = document.getElementById("assistant-error-msg");

  let activeResumeId = null;
  let editingSugId = null;

  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }

  function showErr(msg) {
    if (!errEl) return;
    errEl.textContent = msg;
    errEl.classList.remove("hidden");
  }

  function clearErr() {
    if (errEl) errEl.classList.add("hidden");
  }

  function setStatus(msg) {
    if (!statusEl) return;
    if (!msg) { statusEl.classList.add("hidden"); return; }
    statusEl.textContent = msg;
    statusEl.classList.remove("hidden");
  }

  function renderImprovements(data) {
    if (!bodyEl) return;
    const suggestions = data.suggestions || [];
    const weak = data.weak_sections || [];
    const missingKw = data.missing_keywords || [];

    if (!suggestions.length) {
      if (dlBtn) dlBtn.classList.add("hidden");
      bodyEl.innerHTML = `<p class="py-4 text-center text-muted">Click <strong>Generate Suggestions</strong> to analyze your primary resume and create before-and-after improvements.</p>`;
      return;
    }

    if (dlBtn) dlBtn.classList.remove("hidden");
    setStatus(`Target Role: ${data.target_role || "Auto"} • ${data.accepted_count || 0} accepted, ${data.rejected_count || 0} rejected, ${data.pending_count || 0} pending • Original resume preserved.`);

    const weakHtml = weak.length
      ? `<div class="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200 space-y-1.5">
           <span class="text-[10px] font-bold uppercase tracking-wider text-amber-800 block">Weak Sections Identified (${weak.length})</span>
           <div class="flex flex-wrap gap-1.5">${weak.map(w => `<span class="px-2 py-0.5 rounded bg-white border border-amber-200 text-amber-800 text-[10px] font-semibold">${esc(w.section)}: ${w.score}/${w.max_score}</span>`).join("")}</div>
         </div>`
      : "";

    const kwHtml = missingKw.length
      ? `<div class="p-3.5 rounded-xl bg-red-50/60 border border-red-200 space-y-1.5">
           <span class="text-[10px] font-bold uppercase tracking-wider text-red-800 block">Missing Keywords for ${esc(data.target_role)}</span>
           <div class="flex flex-wrap gap-1.5">${missingKw.map(k => `<span class="px-2 py-0.5 rounded bg-white border border-red-200 text-red-700 text-[10px] font-semibold">${esc(k)}</span>`).join("")}</div>
           <p class="text-[10px] text-red-800">Only add keywords that reflect skills you genuinely have.</p>
         </div>`
      : "";

    const cardsHtml = suggestions.map(s => {
      const st = s.status || "pending";
      const badgeCls = st === "accepted"
        ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
        : (st === "rejected" ? "bg-slate-100 text-slate-600 border border-slate-200" : "bg-blue-50 text-primary border border-blue-200");
      const effectiveAfter = s.edited_text != null ? s.edited_text : s.after_text;
      const isEditing = editingSugId === s.id;

      return `
        <div class="p-4 rounded-xl bg-slate-50/70 border border-border space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span class="text-[10px] font-bold uppercase tracking-wider text-primary mr-2">${esc(s.section)}</span>
              <span class="font-bold text-text">${esc(s.title)}</span>
            </div>
            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold capitalize ${badgeCls}">${esc(st)}</span>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div class="p-3 rounded-lg bg-white border border-red-100 space-y-1">
              <span class="text-[10px] font-bold uppercase text-red-600 block">Before</span>
              <p class="text-[11px] text-slate-600 leading-relaxed whitespace-pre-wrap">${esc(s.before_text)}</p>
            </div>
            <div class="p-3 rounded-lg bg-white border border-emerald-200 space-y-1">
              <span class="text-[10px] font-bold uppercase text-emerald-700 block">After ${s.edited_text != null ? "(Edited)" : "(Suggested)"}</span>
              ${isEditing
                ? `<textarea data-edit-area="${esc(s.id)}" rows="3" class="w-full p-2 rounded border border-border text-[11px] text-text focus:outline-none focus:ring-2 focus:ring-primary/20">${esc(effectiveAfter)}</textarea>`
                : `<p class="text-[11px] text-text leading-relaxed whitespace-pre-wrap">${esc(effectiveAfter)}</p>`}
            </div>
          </div>

          <p class="text-[10px] text-muted italic">${esc(s.reason || "")}</p>

          <div class="flex flex-wrap items-center justify-end gap-1.5">
            ${isEditing
              ? `<button type="button" data-sug-action="save-edit" data-sug-id="${esc(s.id)}" class="px-3 py-1 rounded-lg bg-emerald-600 text-white text-[11px] font-semibold hover:bg-emerald-700">Save &amp; Accept</button>
                 <button type="button" data-sug-action="cancel-edit" class="px-3 py-1 rounded-lg border border-border bg-white text-slate-700 text-[11px] font-semibold">Cancel</button>`
              : `<button type="button" data-sug-action="edit" data-sug-id="${esc(s.id)}" class="px-2.5 py-1 rounded-lg border border-border bg-white text-slate-700 text-[11px] font-semibold hover:bg-slate-100">Edit</button>
                 <button type="button" data-sug-action="reject" data-sug-id="${esc(s.id)}" class="px-2.5 py-1 rounded-lg border border-red-200 bg-red-50 text-red-700 text-[11px] font-semibold hover:bg-red-100">Reject</button>
                 <button type="button" data-sug-action="accept" data-sug-id="${esc(s.id)}" class="px-2.5 py-1 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 text-[11px] font-semibold hover:bg-emerald-100">Accept</button>`}
          </div>
        </div>
      `;
    }).join("");

    bodyEl.innerHTML = `<div class="grid grid-cols-1 md:grid-cols-2 gap-3">${weakHtml}${kwHtml}</div><div class="space-y-3">${cardsHtml}</div>`;

    bodyEl.querySelectorAll("button[data-sug-action]").forEach(btn => {
      btn.onclick = async () => {
        const act = btn.dataset.sugAction;
        const sid = btn.dataset.sugId;
        if (act === "edit") { editingSugId = sid; renderImprovements(data); return; }
        if (act === "cancel-edit") { editingSugId = null; renderImprovements(data); return; }
        let payload = null;
        if (act === "accept") payload = { status: "accepted" };
        if (act === "reject") payload = { status: "rejected" };
        if (act === "save-edit") {
          const ta = bodyEl.querySelector(`textarea[data-edit-area="${sid}"]`);
          payload = { status: "accepted", edited_text: ta ? ta.value : "" };
        }
        if (!payload || !activeResumeId) return;
        clearErr();
        const r = await fetch(`/api/v1/resumes/${encodeURIComponent(activeResumeId)}/improvements/${encodeURIComponent(sid)}`, {
          method: "PATCH",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!r.ok) { const e = await r.json().catch(() => ({})); showErr(e.detail || "Failed to save suggestion."); return; }
        editingSugId = null;
        renderImprovements(await r.json());
      };
    });
  }

  async function resolveActiveResume() {
    const r = await fetch("/api/v1/resumes/my-resumes", { headers: { "Authorization": `Bearer ${token}` } });
    if (!r.ok) return null;
    const list = await r.json();
    const active = list.find(x => x.is_primary) || list[0] || null;
    activeResumeId = active ? active.id : null;
    return activeResumeId;
  }

  async function loadExisting() {
    const id = await resolveActiveResume();
    if (!id) return;
    const r = await fetch(`/api/v1/resumes/${encodeURIComponent(id)}/improvements`, {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (r.ok) renderImprovements(await r.json());
  }

  if (genBtn) {
    genBtn.onclick = async () => {
      clearErr();
      const id = activeResumeId || await resolveActiveResume();
      if (!id) { showErr("Please upload a resume first."); return; }
      genBtn.disabled = true;
      setStatus("Analyzing your resume and generating improvement suggestions…");
      try {
        const r = await fetch(`/api/v1/resumes/${encodeURIComponent(id)}/improvements/generate`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({ target_role: (roleSelect && roleSelect.value) || null }),
        });
        if (!r.ok) { const e = await r.json().catch(() => ({})); showErr(e.detail || "Failed to generate suggestions."); return; }
        renderImprovements(await r.json());
      } finally {
        genBtn.disabled = false;
      }
    };
  }

  if (dlBtn) {
    dlBtn.onclick = async () => {
      clearErr();
      if (!activeResumeId) return;
      const r = await fetch(`/api/v1/resumes/${encodeURIComponent(activeResumeId)}/improvements/download-pdf`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!r.ok) { const e = await r.json().catch(() => ({})); showErr(e.detail || "Failed to download improved PDF."); return; }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "SmartHire_Improved_Resume.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    };
  }

  loadExisting();
});
</script>
"""


@router.get("/my-resume", response_class=HTMLResponse, summary="Candidate Resume Management")
def serve_my_resume():
    return HTMLResponse(load_stitch_page("smarthire_ai_my_resume", extra_script=DASHBOARD_SCRIPT + RESUME_SCRIPT + RESUME_IMPROVEMENT_SCRIPT))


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
  let charts = { score: null, radar: null, comparison: null, rating: null, comm: null, conf: null, skill: null, filler: null };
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
    const wp = data.weighted_pillars || {};
    const comm = data.communication || {};
    const fw = data.filler_stats || {};
    const cats = data.category_averages || {};

    function ratingBadgeCls(rating) {
      if (rating === "Excellent") return "bg-emerald-50 text-emerald-700 border-emerald-200";
      if (rating === "Good") return "bg-blue-50 text-primary border-blue-200";
      if (rating === "Average") return "bg-amber-50 text-amber-700 border-amber-200";
      if (rating === "Needs Improvement") return "bg-orange-50 text-orange-700 border-orange-200";
      if (rating === "Poor") return "bg-red-50 text-red-700 border-red-200";
      return "bg-slate-100 text-slate-600 border-slate-200";
    }

    document.getElementById("kpi-completed").textContent = sum.total_completed ?? 0;
    document.getElementById("kpi-total-sessions").textContent = `of ${sum.total_sessions ?? 0} total (${sum.completion_rate ?? 0}%)`;
    document.getElementById("bar-completion-rate").style.width = `${Math.min(100, Math.round(sum.completion_rate || 0))}%`;

    const hasCompleted = (sum.total_completed || 0) > 0;
    const avgOverall = hasCompleted ? Number(wp.overall_weighted_score ?? sum.average_score ?? 0) : 0;
    const overallRating = hasCompleted ? (wp.performance_rating || sum.performance_rating || "Average") : "No Data";
    document.getElementById("kpi-avg-score").textContent = hasCompleted ? avgOverall.toFixed(1) : "—";

    const sTrendAll = data.score_trend || [];
    const latestPoint = sTrendAll.length > 0 ? sTrendAll[sTrendAll.length - 1] : null;
    const latestScoreEl = document.getElementById("kpi-latest-score");
    const latestDateEl = document.getElementById("kpi-latest-date");
    const latestPdfBtn = document.getElementById("download-latest-pdf-btn");
    if (latestScoreEl) latestScoreEl.textContent = latestPoint ? Number(latestPoint.overall_score).toFixed(1) : "—";
    if (latestDateEl) latestDateEl.textContent = latestPoint ? `${latestPoint.role_title || "Interview"} • ${latestPoint.date || ""}` : "No completed interview yet";
    if (latestPdfBtn) {
      if (latestPoint && latestPoint.session_id) {
        latestPdfBtn.classList.remove("hidden");
        latestPdfBtn.onclick = async () => {
          const orig = latestPdfBtn.innerHTML;
          latestPdfBtn.disabled = true;
          latestPdfBtn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">refresh</span><span>Generating PDF...</span>';
          try {
            const r = await fetch(`/api/v1/interviews/sessions/${latestPoint.session_id}/report/pdf`, {
              headers: { "Authorization": `Bearer ${token}` }
            });
            if (!r.ok) throw new Error("Failed");
            const blob = await r.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `SmartHire_Report_${latestPoint.session_id.substring(0, 8)}.pdf`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            URL.revokeObjectURL(url);
          } catch (e) {
            alert("Could not download PDF report.");
          } finally {
            latestPdfBtn.disabled = false;
            latestPdfBtn.innerHTML = orig;
          }
        };
      } else {
        latestPdfBtn.classList.add("hidden");
      }
    }

    const rBadge = document.getElementById("kpi-rating-badge");
    if (rBadge) {
      rBadge.textContent = overallRating;
      rBadge.className = `px-2 py-0.5 rounded-full text-[10px] font-bold border ${ratingBadgeCls(overallRating)}`;
    }
    const pPill = document.getElementById("pillar-rating-pill");
    if (pPill) {
      pPill.textContent = hasCompleted ? `${avgOverall.toFixed(1)}/100 • ${overallRating}` : "No Data";
      pPill.className = `px-2.5 py-1 rounded-full text-[11px] font-bold border self-start sm:self-auto ${ratingBadgeCls(overallRating)}`;
    }

    function setPillar(id, barId, val) {
      const el = document.getElementById(id);
      const bar = document.getElementById(barId);
      if (el) el.textContent = hasCompleted ? `${Number(val || 0).toFixed(1)}` : "—";
      if (bar) bar.style.width = hasCompleted ? `${Math.min(100, Math.max(0, Math.round(Number(val || 0))))}%` : "0%";
    }
    setPillar("pillar-comm", "bar-pillar-comm", wp.communication_score);
    setPillar("pillar-conf", "bar-pillar-conf", wp.confidence_score);
    setPillar("pillar-tech", "bar-pillar-tech", wp.technical_relevance_score);
    setPillar("pillar-prof", "bar-pillar-prof", wp.professionalism_score);

    const strongBox = document.getElementById("strongest-skills-list");
    const weakBox = document.getElementById("weakest-skills-list");
    const recBox = document.getElementById("recommendations-list");
    if (strongBox) {
      const st = data.strongest_skills || [];
      strongBox.innerHTML = st.length > 0
        ? st.map(s => `<span class="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">${s}</span>`).join("")
        : '<span class="text-muted">No strongest skills recorded yet.</span>';
    }
    if (weakBox) {
      const wk = data.weakest_skills || [];
      weakBox.innerHTML = wk.length > 0
        ? wk.map(s => `<span class="px-2.5 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200 font-semibold">${s}</span>`).join("")
        : '<span class="text-muted">No skill gaps identified yet.</span>';
    }
    if (recBox) {
      const recs = data.recommendations || [];
      recBox.innerHTML = recs.length > 0
        ? recs.map(r => `<li class="flex items-start gap-1.5"><span class="text-primary font-bold">•</span><span>${r}</span></li>`).join("")
        : '<li class="text-muted">Complete an interview to receive personalized recommendations.</li>';
    }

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

    // 2. Skill Assessment Radar Chart
    destroyChart("radar");
    setEmptyState("skillRadarEmpty", !hasCompleted);
    if (hasCompleted && typeof Chart !== "undefined") {
      charts.radar = new Chart(document.getElementById("skillRadarChart"), {
        type: "radar",
        data: {
          labels: ["Communication (30%)", "Confidence (25%)", "Tech Relevance (30%)", "Professionalism (15%)"],
          datasets: [{
            label: "Average Score",
            data: [
              wp.communication_score || 0,
              wp.confidence_score || 0,
              wp.technical_relevance_score || 0,
              wp.professionalism_score || 0,
            ],
            backgroundColor: "rgba(37, 99, 235, 0.16)",
            borderColor: "#2563EB",
            pointBackgroundColor: "#2563EB",
            borderWidth: 2,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { r: { beginAtZero: true, max: 100, ticks: { stepSize: 25 } } },
        },
      });
    }

    // 3. Performance Comparison Chart (Previous Avg vs Latest)
    destroyChart("comparison");
    const cmp = data.comparison || {};
    const hasCmp = !!cmp.has_previous;
    setEmptyState("comparisonBarEmpty", !hasCmp);
    if (hasCmp && typeof Chart !== "undefined") {
      const cmpLabels = ["Overall", "Communication", "Confidence", "Tech Relevance", "Professionalism"];
      const cmpKeys = ["overall", "communication", "confidence", "technical_relevance", "professionalism"];
      charts.comparison = new Chart(document.getElementById("comparisonBarChart"), {
        type: "bar",
        data: {
          labels: cmpLabels,
          datasets: [
            {
              label: "Previous Average",
              data: cmpKeys.map(k => (cmp.previous_avg || {})[k] || 0),
              backgroundColor: "#94A3B8",
              borderRadius: 5,
            },
            {
              label: "Latest Interview",
              data: cmpKeys.map(k => (cmp.latest || {})[k] || 0),
              backgroundColor: "#2563EB",
              borderRadius: 5,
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

    // 7. Performance Distribution Doughnut Chart
    destroyChart("rating");
    const rDist = data.rating_distribution || {};
    const rLabels = ["Excellent", "Good", "Average", "Needs Improvement", "Poor"];
    const rVals = rLabels.map(l => rDist[l] || 0);
    const hasDist = rVals.some(v => v > 0);
    setEmptyState("ratingDistEmpty", !hasDist);
    if (hasDist && typeof Chart !== "undefined") {
      charts.rating = new Chart(document.getElementById("ratingDistChart"), {
        type: "doughnut",
        data: {
          labels: rLabels,
          datasets: [{
            data: rVals,
            backgroundColor: ["#10B981", "#2563EB", "#F59E0B", "#F97316", "#EF4444"],
            borderWidth: 2,
            borderColor: "#FFFFFF",
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 10 } } } },
        },
      });
    }

    // 4. Communication Analysis Chart
    destroyChart("comm");
    const ca = data.communication_analysis || {};
    const commVals = [ca.speech_clarity || 0, ca.grammar_quality || 0, ca.filler_control || 0, ca.speaking_pace || 0];
    const hasComm = commVals.some(v => v > 0);
    setEmptyState("commAnalysisEmpty", !hasComm);
    if (hasComm && typeof Chart !== "undefined") {
      charts.comm = new Chart(document.getElementById("commAnalysisChart"), {
        type: "bar",
        data: {
          labels: ["Speech Clarity", "Grammar / Structure", "Filler Control", "Speaking Pace"],
          datasets: [{
            label: "Score (0–100)",
            data: commVals,
            backgroundColor: ["#2563EB", "#4F46E5", "#14B8A6", "#0EA5E9"],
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

    // 5. Confidence Analysis Chart (shows ONLY real recorded metrics)
    destroyChart("conf");
    const cf = data.confidence_analysis || {};
    const confLabels = ["Confidence Indicator", "Hesitation Control"];
    const confVals = [cf.confidence_indicator || 0, cf.hesitation_control || 0];
    const confColors = ["#6366F1", "#10B981"];
    if (cf.has_eye_contact_data && cf.eye_contact_consistency != null) {
      confLabels.push("Eye-Contact Consistency");
      confVals.push(cf.eye_contact_consistency);
      confColors.push("#0EA5E9");
    }
    const confNote = document.getElementById("confidence-chart-note");
    if (confNote) {
      confNote.textContent = cf.has_eye_contact_data
        ? "Vocal • Hesitation • Opted-in Eye-Contact"
        : "Vocal • Hesitation (enable webcam tracking for eye-contact)";
    }
    const hasConf = confVals.some(v => v > 0);
    setEmptyState("confAnalysisEmpty", !hasConf);
    if (hasConf && typeof Chart !== "undefined") {
      charts.conf = new Chart(document.getElementById("confAnalysisChart"), {
        type: "bar",
        data: {
          labels: confLabels,
          datasets: [{
            label: "Score (0–100)",
            data: confVals,
            backgroundColor: confColors,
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
            <td class="py-3 px-4 text-muted capitalize">${(s.interview_type || "mixed").replace("_", " ")}</td>
            <td class="py-3 px-4"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold border capitalize ${badge}">${(s.status || "").replace("_", " ")}</span></td>
            <td class="py-3 px-4 font-bold text-primary">${s.status === "completed" ? Number(s.overall_score).toFixed(1) + "/100" : "—"}</td>
            <td class="py-3 px-4">${s.performance_rating ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold border ${ratingBadgeCls(s.performance_rating)}">${s.performance_rating}</span>` : "—"}</td>
            <td class="py-3 px-4 text-muted">${s.filler_words_count ?? 0}</td>
            <td class="py-3 px-4 text-right whitespace-nowrap space-x-2">
              <a href="/candidate-assessment-report?session_id=${s.session_id}" class="text-primary font-semibold hover:underline">View</a>
              ${s.status === "completed" ? `<button type="button" data-pdf-sid="${s.session_id}" class="download-history-pdf-btn px-2 py-1 rounded-lg bg-blue-50 text-primary border border-blue-100 text-[10px] font-bold hover:bg-blue-100 transition-colors">PDF</button>` : ""}
            </td>
          </tr>
        `;
      }).join("");
      tbody.querySelectorAll(".download-history-pdf-btn").forEach(btn => {
        btn.onclick = async () => {
          const sid = btn.dataset.pdfSid;
          const orig = btn.textContent;
          btn.textContent = "...";
          btn.disabled = true;
          try {
            const r = await fetch(`/api/v1/interviews/sessions/${sid}/report/pdf`, {
              headers: { "Authorization": `Bearer ${token}` }
            });
            if (!r.ok) throw new Error("Failed");
            const blob = await r.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `SmartHire_Report_${sid.substring(0, 8)}.pdf`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            URL.revokeObjectURL(url);
          } catch (e) {
            alert("Could not download PDF report.");
          } finally {
            btn.textContent = orig;
            btn.disabled = false;
          }
        };
      });
    }
  }

  let lastQueryStr = "";

  async function loadAnalytics(queryStr = "") {
    lastQueryStr = queryStr;
    const loadingBanner = document.getElementById("analytics-loading-banner");
    const errBanner = document.getElementById("analytics-error-banner");
    const errText = document.getElementById("analytics-error-text");

    if (!token) {
      if (loadingBanner) loadingBanner.classList.add("hidden");
      if (errBanner) errBanner.classList.add("hidden");
      document.getElementById("analytics-auth-notice").classList.remove("hidden");
      document.getElementById("analytics-sessions-tbody").innerHTML = `<tr><td colspan="8" class="py-8 text-center text-muted">Please log in to view your real interview analytics.</td></tr>`;
      return;
    }

    if (loadingBanner) loadingBanner.classList.remove("hidden");
    if (errBanner) errBanner.classList.add("hidden");

    try {
      const resp = await fetch(`/api/v1/interviews/analytics/candidate${queryStr}`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (resp.status === 401) {
        document.getElementById("analytics-auth-notice").classList.remove("hidden");
        throw new Error("Session expired. Please log in again.");
      }
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const welcomeEl = document.getElementById("analytics-welcome-heading");
      if (welcomeEl) welcomeEl.textContent = `Welcome back, ${data.candidate_name}!`;
      document.getElementById("analytics-subtitle").textContent =
        `Showing real interview performance for ${data.candidate_name}` +
        (data.filter_start_date ? ` from ${data.filter_start_date}` : "") +
        (data.filter_end_date ? ` to ${data.filter_end_date}` : " (all time)");
      renderDashboard(data);
    } catch (err) {
      if (errText) errText.textContent = `Failed to load analytics (${err.message}).`;
      if (errBanner) errBanner.classList.remove("hidden");
      document.getElementById("analytics-sessions-tbody").innerHTML =
        `<tr><td colspan="8" class="py-8 text-center text-red-600 font-semibold">Failed to load analytics (${err.message}).</td></tr>`;
    } finally {
      if (loadingBanner) loadingBanner.classList.add("hidden");
    }
  }

  const retryBtn = document.getElementById("analytics-retry-btn");
  if (retryBtn) {
    retryBtn.onclick = () => loadAnalytics(lastQueryStr);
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


FIVE_PILLAR_ANALYTICS_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", async () => {
  const token = localStorage.getItem("smarthire_token");
  const errBanner = document.getElementById("pa-error-banner");
  const noticeBanner = document.getElementById("pa-notice-banner");
  const qModal = document.getElementById("pa-question-modal");
  const qModalBody = document.getElementById("pa-modal-body");
  const qModalTitle = document.getElementById("pa-modal-title");
  const qModalClose = document.getElementById("pa-modal-close");

  if (qModalClose && qModal) qModalClose.onclick = () => qModal.classList.add("hidden");

  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }

  function showEmpty(id, show) {
    const el = document.getElementById(id);
    if (el) el.classList.toggle("hidden", !show);
  }

  function statusBadge(st) {
    if (st === "Correct") return "bg-emerald-50 text-emerald-700 border border-emerald-200";
    if (st === "Partially Correct") return "bg-amber-50 text-amber-800 border border-amber-200";
    if (st === "Incorrect") return "bg-red-50 text-red-700 border border-red-200";
    return "bg-slate-100 text-slate-600 border border-slate-200";
  }

  let charts = [];
  function destroyCharts() { charts.forEach(c => c && c.destroy()); charts = []; }

  function openQuestionModal(ev) {
    if (!qModal || !qModalBody) return;
    if (qModalTitle) qModalTitle.textContent = `Question #${ev.question_number} — ${ev.related_skill || ev.category} (${ev.score_out_of_10}/10)`;
    const crit = ev.criteria_scores || {};
    const critRows = Object.entries(crit).map(([k, v]) => `
      <div class="space-y-0.5">
        <div class="flex justify-between text-[11px]"><span class="capitalize font-medium text-text">${esc(k.replace(/_/g, " "))}</span><span class="font-bold text-primary">${v} / 10</span></div>
        <div class="w-full h-1.5 rounded-full bg-slate-100 overflow-hidden"><div class="h-full bg-primary rounded-full" style="width:${Math.min(100, Number(v||0)*10)}%"></div></div>
      </div>
    `).join("");

    const listBlock = (title, items, cls) => (items && items.length)
      ? `<div class="p-3 rounded-xl border ${cls} space-y-1"><span class="text-[10px] font-bold uppercase tracking-wider block">${esc(title)}</span><ul class="list-disc pl-4 space-y-0.5">${items.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`
      : "";

    qModalBody.innerHTML = `
      <div class="p-3.5 rounded-xl bg-slate-50 border border-border space-y-1">
        <span class="text-[10px] font-bold uppercase tracking-wider text-muted block">Question</span>
        <p class="font-semibold text-text leading-relaxed">${esc(ev.question_text)}</p>
      </div>
      <div class="p-3.5 rounded-xl bg-blue-50/40 border border-blue-100 space-y-1">
        <span class="text-[10px] font-bold uppercase tracking-wider text-primary block">Candidate's Actual Answer</span>
        <p class="text-slate-700 leading-relaxed whitespace-pre-wrap">${ev.candidate_answer ? esc(ev.candidate_answer) : "<em class='text-muted'>No answer submitted (Unanswered — 0/10).</em>"}</p>
      </div>
      ${critRows ? `<div class="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3.5 rounded-xl bg-slate-50 border border-border">${critRows}</div>` : ""}
      ${listBlock("What Went Well", ev.what_went_well, "bg-emerald-50/60 border-emerald-200 text-emerald-900")}
      ${listBlock("What Was Missing", ev.what_was_missing, "bg-amber-50/60 border-amber-200 text-amber-900")}
      ${listBlock("Technical Mistakes", ev.technical_mistakes, "bg-red-50/60 border-red-200 text-red-900")}
      ${listBlock("Concepts to Include", ev.required_concepts, "bg-slate-50 border-border text-slate-800")}
      ${ev.improved_sample_answer ? `<div class="p-3.5 rounded-xl bg-indigo-50/50 border border-indigo-200 space-y-1"><span class="text-[10px] font-bold uppercase tracking-wider text-indigo-800 block">Reference Sample Answer</span><p class="text-slate-700 leading-relaxed">${esc(ev.improved_sample_answer)}</p></div>` : ""}
      ${listBlock("Improvement Suggestions", ev.improvement_suggestions, "bg-blue-50/50 border-blue-200 text-blue-900")}
    `;
    qModal.classList.remove("hidden");
  }

  if (!token) {
    if (errBanner) { errBanner.textContent = "Please log in as a candidate to view your performance analytics."; errBanner.classList.remove("hidden"); }
    return;
  }

  try {
    const res = await fetch("/api/v1/interviews/analytics/performance-summary", {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      if (errBanner) { errBanner.textContent = err.detail || "Unable to load performance analytics."; errBanner.classList.remove("hidden"); }
      return;
    }
    const data = await res.json();

    if (noticeBanner && (!data.data_complete || data.status_message)) {
      noticeBanner.textContent = data.status_message || "";
      noticeBanner.classList.toggle("hidden", data.data_complete);
    }

    const ov = data.overview;
    if (ov) {
      document.getElementById("pa-overall-score").textContent = `${ov.overall_score}/100`;
      document.getElementById("pa-total-completed").textContent = ov.total_completed_interviews;
      document.getElementById("pa-avg-score").textContent = `${ov.average_score}/100`;
      document.getElementById("pa-latest-score").textContent = `${ov.latest_score}/100`;
      document.getElementById("pa-highest-score").textContent = `${ov.highest_score}/100`;
      const rb = document.getElementById("pa-rating-badge");
      if (rb) rb.textContent = ov.rating;
    }

    destroyCharts();
    const cs = data.category_scores;
    if (window.Chart && cs) {
      const radarCtx = document.getElementById("paRadarChart");
      if (radarCtx) {
        charts.push(new Chart(radarCtx, {
          type: "radar",
          data: {
            labels: ["Technical (30%)", "Communication (25%)", "Problem Solving (20%)", "Confidence (15%)", "Relevance (10%)"],
            datasets: [{
              label: "Candidate Score",
              data: [cs.technical_knowledge || 0, cs.communication_skills || 0, cs.problem_solving || 0, cs.confidence_professionalism ?? 0, cs.answer_relevance || 0],
              backgroundColor: "rgba(37, 99, 235, 0.18)",
              borderColor: "#2563EB",
              borderWidth: 2,
              pointBackgroundColor: "#2563EB",
            }],
          },
          options: { responsive: true, maintainAspectRatio: false, scales: { r: { beginAtZero: true, max: 100 } }, plugins: { legend: { display: false } } },
        }));
      }

      const catCtx = document.getElementById("paCategoryBarChart");
      if (catCtx) {
        charts.push(new Chart(catCtx, {
          type: "bar",
          data: {
            labels: ["Technical", "Comm.", "Prob. Solv.", "Confidence", "Relevance"],
            datasets: [{
              label: "Score / 100",
              data: [cs.technical_knowledge || 0, cs.communication_skills || 0, cs.problem_solving || 0, cs.confidence_professionalism ?? 0, cs.answer_relevance || 0],
              backgroundColor: ["#2563EB", "#0EA5E9", "#8B5CF6", "#10B981", "#F59E0B"],
              borderRadius: 6,
            }],
          },
          options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 100 } }, plugins: { legend: { display: false } } },
        }));
      }
    } else {
      showEmpty("paRadarEmpty", true);
      showEmpty("paCategoryEmpty", true);
    }

    // Trend Chart
    const trend = data.trend || [];
    if (window.Chart && trend.length > 0) {
      charts.push(new Chart(document.getElementById("paTrendChart"), {
        type: "line",
        data: {
          labels: trend.map(t => t.label),
          datasets: [{ label: "Overall Score", data: trend.map(t => t.score), borderColor: "#2563EB", backgroundColor: "rgba(37,99,235,0.1)", fill: true, tension: 0.3 }],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 100 } } },
      }));
    } else {
      showEmpty("paTrendEmpty", true);
    }

    // Question-wise Bar Chart & Table
    const qList = data.question_evaluations || [];
    const qCount = document.getElementById("pa-question-count");
    if (qCount) qCount.textContent = `${qList.length} ${qList.length === 1 ? "question" : "questions"}`;

    if (window.Chart && qList.length > 0) {
      charts.push(new Chart(document.getElementById("paQuestionBarChart"), {
        type: "bar",
        data: {
          labels: qList.map(q => `Q${q.question_number}`),
          datasets: [{ label: "Score / 10", data: qList.map(q => q.score_out_of_10), backgroundColor: "#2563EB", borderRadius: 6 }],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 10 } }, plugins: { legend: { display: false } } },
      }));
    } else {
      showEmpty("paQuestionEmpty", true);
    }

    const qTbody = document.getElementById("pa-questions-tbody");
    if (qTbody) {
      if (!qList.length) {
        qTbody.innerHTML = `<tr><td colspan="4" class="py-8 text-center text-muted">No evaluated interview questions yet.</td></tr>`;
      } else {
        qTbody.innerHTML = qList.map((q, i) => `
          <tr data-q-idx="${i}" class="hover:bg-blue-50/40 cursor-pointer transition-colors">
            <td class="py-3 px-4 font-bold text-primary">Q${q.question_number}</td>
            <td class="py-3 px-4 text-text font-medium">${esc(q.question_text)}</td>
            <td class="py-3 px-4 font-bold text-text">${q.score_out_of_10} / 10</td>
            <td class="py-3 px-4"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${statusBadge(q.evaluation_status)}">${esc(q.evaluation_status)}</span></td>
          </tr>
        `).join("");
        qTbody.querySelectorAll("tr[data-q-idx]").forEach(tr => {
          tr.onclick = () => openQuestionModal(qList[Number(tr.dataset.qIdx)]);
        });
      }
    }

    // Technical Skill Analysis Bar Chart
    const topics = (data.technical && data.technical.topic_scores) || [];
    if (window.Chart && topics.length > 0) {
      charts.push(new Chart(document.getElementById("paTopicBarChart"), {
        type: "bar",
        data: {
          labels: topics.map(t => t.topic),
          datasets: [{ label: "Topic Score", data: topics.map(t => t.score), backgroundColor: "#10B981", borderRadius: 6 }],
        },
        options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, scales: { x: { beginAtZero: true, max: 100 } }, plugins: { legend: { display: false } } },
      }));
    } else {
      showEmpty("paTopicEmpty", true);
    }

    // Strengths & Weaknesses
    const swEl = document.getElementById("pa-strengths-weaknesses");
    if (swEl && ((data.strengths || []).length || (data.weaknesses || []).length)) {
      const sHtml = (data.strengths || []).map(x => `<div class="p-3 rounded-xl bg-emerald-50 border border-emerald-200"><div class="flex justify-between font-bold text-emerald-800"><span>Strength: ${esc(x.area)}</span><span>${x.score}/100</span></div><p class="text-[11px] text-emerald-900 mt-0.5">${esc(x.explanation)}</p></div>`).join("");
      const wHtml = (data.weaknesses || []).map(x => `<div class="p-3 rounded-xl bg-amber-50 border border-amber-200"><div class="flex justify-between font-bold text-amber-800"><span>Needs Focus: ${esc(x.area)}</span><span>${x.score}/100</span></div><p class="text-[11px] text-amber-900 mt-0.5">${esc(x.explanation)}</p></div>`).join("");
      swEl.innerHTML = sHtml + wHtml;
    }

    // Recommendations
    const recEl = document.getElementById("pa-recommendations");
    if (recEl && (data.recommendations || []).length) {
      recEl.innerHTML = data.recommendations.map(r => `<li>${esc(r)}</li>`).join("");
    }

    // Recent Interview History Table
    const rhTbody = document.getElementById("pa-recent-history-tbody");
    const hist = data.recent_history || [];
    if (rhTbody) {
      if (!hist.length) {
        rhTbody.innerHTML = `<tr><td colspan="5" class="py-8 text-center text-muted">No completed mock interviews yet.</td></tr>`;
      } else {
        rhTbody.innerHTML = hist.map(h => `
          <tr class="hover:bg-slate-50">
            <td class="py-3 px-4 text-muted">${h.date ? new Date(h.date).toLocaleDateString() : "—"}</td>
            <td class="py-3 px-4 font-semibold text-text capitalize">${esc(h.category)}</td>
            <td class="py-3 px-4 text-slate-700">${esc(h.difficulty)}</td>
            <td class="py-3 px-4 font-bold text-primary">${h.overall_score} / 100</td>
            <td class="py-3 px-4"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-50 text-primary">${esc(h.rating)}</span></td>
          </tr>
        `).join("");
      }
    }
  } catch (err) {
    if (errBanner) { errBanner.textContent = "Network error loading analytics: " + err.message; errBanner.classList.remove("hidden"); }
  }

  // Interview Progress Tracking (separate live fetch)
  try {
    const pRes = await fetch("/api/v1/interviews/analytics/progress-tracking", {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (pRes.ok) {
      const pData = await pRes.json();
      const statusEl = document.getElementById("pa-progress-status");
      const badgeEl = document.getElementById("pa-overall-delta-badge");
      const kpisEl = document.getElementById("pa-progress-kpis");
      const insEl = document.getElementById("pa-progress-insights");
      const series = pData.trend_series || [];

      if (statusEl) statusEl.textContent = pData.status_message || "";

      if (pData.comparison_available && pData.improvements) {
        const ov = pData.improvements.overall;
        if (badgeEl) {
          const sign = ov.delta_points >= 0 ? "+" : "";
          const pct = ov.improvement_percentage != null ? ` (${sign}${ov.improvement_percentage}%)` : "";
          badgeEl.textContent = `${sign}${ov.delta_points} pts${pct}`;
          badgeEl.className = "px-2.5 py-1 rounded-full text-[11px] font-bold border self-start sm:self-auto " +
            (ov.delta_points >= 0 ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-red-50 text-red-700 border-red-200");
          badgeEl.classList.remove("hidden");
        }

        if (kpisEl) {
          kpisEl.classList.remove("hidden");
          const cards = [
            ["Overall", pData.improvements.overall],
            ["Technical", pData.improvements.technical_knowledge],
            ["Communication", pData.improvements.communication],
            ["Problem Solving", pData.improvements.problem_solving],
            ["Relevance", pData.improvements.answer_relevance],
          ];
          kpisEl.innerHTML = cards.map(([label, m]) => {
            const sign = m.delta_points >= 0 ? "+" : "";
            const cls = m.delta_points > 0 ? "text-emerald-700" : (m.delta_points < 0 ? "text-red-600" : "text-slate-600");
            const pct = m.improvement_percentage != null ? `${sign}${m.improvement_percentage}%` : "—";
            return `<div class="p-3 rounded-xl bg-slate-50 border border-border"><span class="text-[10px] font-bold uppercase text-muted block">${label}</span><div class="text-sm font-extrabold text-text mt-0.5">${m.first} → ${m.latest}</div><span class="text-[11px] font-bold ${cls}">${sign}${m.delta_points} pts (${pct})</span></div>`;
          }).join("");
        }

        if (window.Chart && series.length >= 2) {
          new Chart(document.getElementById("paProgressChart"), {
            type: "line",
            data: {
              labels: series.map(s => s.label),
              datasets: [
                { label: "Overall", data: series.map(s => s.overall_score), borderColor: "#2563EB", borderWidth: 2.5, tension: 0.3 },
                { label: "Technical", data: series.map(s => s.technical_knowledge), borderColor: "#10B981", tension: 0.3 },
                { label: "Communication", data: series.map(s => s.communication), borderColor: "#0EA5E9", tension: 0.3 },
                { label: "Problem Solving", data: series.map(s => s.problem_solving), borderColor: "#8B5CF6", tension: 0.3 },
                { label: "Relevance", data: series.map(s => s.answer_relevance), borderColor: "#F59E0B", tension: 0.3 },
              ],
            },
            options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 100 } } },
          });
        }

        if (insEl) {
          insEl.classList.remove("hidden");
          const listBox = (title, items, cls) => items.length
            ? `<div class="p-3 rounded-xl border ${cls} space-y-1"><span class="text-[10px] font-bold uppercase tracking-wider block">${esc(title)}</span><ul class="list-disc pl-4 space-y-0.5">${items.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`
            : "";
          insEl.innerHTML = [
            listBox("Improved Skills", (pData.improved_skills || []).map(x => `${x.name}: ${x.first} → ${x.latest} (+${x.delta_points})`), "bg-emerald-50 border-emerald-200 text-emerald-900"),
            listBox("Declined Skills", (pData.declined_skills || []).map(x => `${x.name}: ${x.first} → ${x.latest} (${x.delta_points})`), "bg-red-50 border-red-200 text-red-900"),
            listBox("Previously Weak Topics Improved", (pData.weak_topics_improved || []).map(x => `${x.topic}: ${x.first} → ${x.latest} (+${x.delta_points})`), "bg-blue-50 border-blue-200 text-blue-900"),
            listBox("Topics Remaining Weak", (pData.topics_remaining_weak || []).map(x => `${x.topic} (latest: ${x.latest_score}/100)`), "bg-amber-50 border-amber-200 text-amber-900"),
            listBox("Repeated Mistakes", (pData.repeated_mistakes || []).map(x => `${x.mistake} (${x.occurrences} sessions)`), "bg-red-50/60 border-red-200 text-red-900"),
            listBox("Recommended Next Learning Topics", pData.recommended_next_topics || [], "bg-slate-50 border-border text-slate-800"),
          ].filter(Boolean).join("");
        }
      } else {
        showEmpty("paProgressEmpty", true);
      }
    }
  } catch (_) {}
});
</script>
"""


@router.get("/analytics", response_class=HTMLResponse, summary="Candidate Analytics Dashboard")
def serve_candidate_analytics():
    return HTMLResponse(load_stitch_page("smarthire_ai_candidate_analytics", extra_script=DASHBOARD_SCRIPT + CANDIDATE_ANALYTICS_SCRIPT + FIVE_PILLAR_ANALYTICS_SCRIPT))


RECRUITER_CANDIDATE_MANAGEMENT_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  const tbody = document.getElementById("rcm-candidates-tbody");
  const errEl = document.getElementById("rcm-error-banner");
  const countLabel = document.getElementById("rcm-count-label");
  const searchInput = document.getElementById("rcm-search-input");
  const refreshBtn = document.getElementById("rcm-refresh-btn");
  const totalEl = document.getElementById("rcm-total-candidates");
  const withResumeEl = document.getElementById("rcm-with-resume");
  const avgAtsEl = document.getElementById("rcm-avg-ats");

  let searchTimer = null;
  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }
  function showErr(msg) {
    if (!errEl) return;
    errEl.textContent = msg;
    errEl.classList.remove("hidden");
  }

  async function downloadResume(resumeId, filename) {
    try {
      const r = await fetch(`/api/v1/resumes/download/${encodeURIComponent(resumeId)}`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (!r.ok) { showErr("Unable to download candidate resume."); return; }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename || "resume.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (e) {
      showErr("Network error downloading resume: " + e.message);
    }
  }

  async function loadCandidates() {
    if (!token) {
      showErr("Please sign in as a Recruiter or Admin to view candidates.");
      if (tbody) tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-muted"><a href="/login" class="text-primary font-semibold underline">Sign in</a> to access the candidate pipeline.</td></tr>`;
      return;
    }
    const q = searchInput ? searchInput.value.trim() : "";
    const params = new URLSearchParams({ limit: "100" });
    if (q) params.set("search", q);

    if (errEl) errEl.classList.add("hidden");
    try {
      const res = await fetch(`/api/v1/users/candidates?${params.toString()}`, {
        headers: { "Authorization": `Bearer ${token}` },
      });
      if (res.status === 403 || res.status === 401) {
        const e = await res.json().catch(() => ({}));
        showErr(e.detail || "Recruiter or Admin permission required.");
        if (tbody) tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-red-600 font-medium">${esc(e.detail || "Access denied.")}</td></tr>`;
        return;
      }
      if (!res.ok) { showErr("Failed to load candidates."); return; }
      const candidates = await res.json();

      if (countLabel) countLabel.textContent = `${candidates.length} ${candidates.length === 1 ? "candidate" : "candidates"}`;
      if (totalEl) totalEl.textContent = candidates.length;

      let resumeCount = 0;
      const atsScores = [];
      candidates.forEach(c => {
        const r = c.resumes && c.resumes.length ? c.resumes[0] : null;
        if (r) {
          resumeCount += 1;
          if (r.ats_score != null && Number(r.ats_score) > 0) atsScores.push(Number(r.ats_score));
        }
      });
      if (withResumeEl) withResumeEl.textContent = resumeCount;
      if (avgAtsEl) avgAtsEl.textContent = atsScores.length ? `${Math.round(atsScores.reduce((a,b)=>a+b,0)/atsScores.length)}%` : "—";

      if (!tbody) return;
      if (!candidates.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-muted">No active candidates found.</td></tr>`;
        return;
      }

      tbody.innerHTML = candidates.map(c => {
        const resume = c.resumes && c.resumes.length ? c.resumes[0] : null;
        const prof = c.candidate_profile || {};
        const role = prof.headline || (resume && resume.detected_role) || "Candidate";
        let skills = [];
        if (prof.skills) skills = prof.skills.split(",").map(s => s.trim()).filter(Boolean).slice(0, 4);
        else if (resume && resume.skills && Array.isArray(resume.skills.all_skills)) skills = resume.skills.all_skills.slice(0, 4);
        else if (resume && resume.extracted_skills && Array.isArray(resume.extracted_skills.all_skills)) skills = resume.extracted_skills.all_skills.slice(0, 4);

        const atsVal = resume && Number(resume.ats_score || 0) > 0 ? `${Math.round(resume.ats_score)}/100` : "—";
        const joined = c.created_at ? new Date(c.created_at).toLocaleDateString() : "—";
        const initial = (c.full_name || c.email || "C").charAt(0).toUpperCase();

        return `
          <tr class="hover:bg-slate-50 transition-colors">
            <td class="py-3 px-4 whitespace-nowrap">
              <div class="flex items-center gap-2.5">
                <div class="w-8 h-8 rounded-full bg-blue-100 text-primary font-bold text-xs flex items-center justify-center border border-blue-200">${esc(initial)}</div>
                <div>
                  <div class="font-bold text-text">${esc(c.full_name || "Candidate")}</div>
                  <div class="text-[11px] text-muted">${esc(c.email)}</div>
                </div>
              </div>
            </td>
            <td class="py-3 px-4 text-slate-700 max-w-[220px] truncate" title="${esc(role)}">${esc(role)}</td>
            <td class="py-3 px-4">
              <div class="flex flex-wrap gap-1">${skills.length ? skills.map(s => `<span class="px-2 py-0.5 rounded bg-blue-50 text-primary border border-blue-100 text-[10px] font-semibold">${esc(s)}</span>`).join("") : `<span class="text-muted text-[11px]">—</span>`}</div>
            </td>
            <td class="py-3 px-4 font-bold text-emerald-700 whitespace-nowrap">${esc(atsVal)}</td>
            <td class="py-3 px-4 text-muted whitespace-nowrap">${esc(joined)}</td>
            <td class="py-3 px-4 text-right whitespace-nowrap">
              <div class="inline-flex items-center gap-1.5">
                ${resume ? `<button type="button" data-dl-id="${esc(resume.id)}" data-dl-name="${esc(resume.original_filename || "resume.pdf")}" class="px-2.5 py-1 rounded-lg border border-border bg-white text-slate-700 hover:bg-slate-100 text-[11px] font-semibold">Resume</button>` : ""}
                <a href="/recruiter-candidate-analytics?candidate_id=${encodeURIComponent(c.id)}" class="px-2.5 py-1 rounded-lg bg-primary text-white hover:bg-primary-hover text-[11px] font-semibold">Analytics</a>
              </div>
            </td>
          </tr>
        `;
      }).join("");

      tbody.querySelectorAll("button[data-dl-id]").forEach(btn => {
        btn.onclick = () => downloadResume(btn.dataset.dlId, btn.dataset.dlName);
      });
    } catch (e) {
      showErr("Network error loading candidates: " + e.message);
    }
  }

  if (searchInput) searchInput.addEventListener("input", () => { if (searchTimer) clearTimeout(searchTimer); searchTimer = setTimeout(loadCandidates, 250); });
  if (refreshBtn) refreshBtn.addEventListener("click", loadCandidates);
  loadCandidates();
});
</script>
"""


RECRUITER_CANDIDATE_ANALYTICS_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  const selectEl = document.getElementById("rca-candidate-select");
  const errEl = document.getElementById("rca-error-banner");
  const noticeEl = document.getElementById("rca-notice-banner");
  let charts = [];

  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }
  function destroyCharts() { charts.forEach(c => c && c.destroy()); charts = []; }
  function showEmpty(id, show) { const el = document.getElementById(id); if (el) el.classList.toggle("hidden", !show); }
  function showErr(msg) { if (errEl) { errEl.textContent = msg; errEl.classList.remove("hidden"); } }
  function statusBadge(st) {
    if (st === "Correct") return "bg-emerald-50 text-emerald-700 border border-emerald-200";
    if (st === "Partially Correct") return "bg-amber-50 text-amber-800 border border-amber-200";
    if (st === "Incorrect") return "bg-red-50 text-red-700 border border-red-200";
    return "bg-slate-100 text-slate-600 border border-slate-200";
  }

  async function loadCandidateAnalytics(candidateId) {
    if (!candidateId) return;
    if (errEl) errEl.classList.add("hidden");
    if (noticeEl) noticeEl.classList.add("hidden");
    destroyCharts();

    try {
      const [sumRes, progRes] = await Promise.all([
        fetch(`/api/v1/interviews/analytics/performance-summary?candidate_id=${encodeURIComponent(candidateId)}`, { headers: { "Authorization": `Bearer ${token}` } }),
        fetch(`/api/v1/interviews/analytics/progress-tracking?candidate_id=${encodeURIComponent(candidateId)}`, { headers: { "Authorization": `Bearer ${token}` } }),
      ]);

      if (!sumRes.ok) {
        const e = await sumRes.json().catch(() => ({}));
        showErr(e.detail || "Unable to load candidate analytics.");
        return;
      }

      const data = await sumRes.json();
      const prog = progRes.ok ? await progRes.json() : null;

      if (noticeEl && data.status_message && !data.data_complete) {
        noticeEl.textContent = data.status_message;
        noticeEl.classList.remove("hidden");
      }

      const ov = data.overview;
      document.getElementById("rca-overall").textContent = ov ? `${ov.overall_score}/100` : "—";
      document.getElementById("rca-rating").textContent = ov ? ov.rating : "—";
      document.getElementById("rca-completed").textContent = ov ? ov.total_completed_interviews : 0;
      document.getElementById("rca-average").textContent = ov ? `${ov.average_score}/100` : "—";
      document.getElementById("rca-latest").textContent = ov ? `${ov.latest_score}/100` : "—";

      const cs = data.category_scores;
      if (window.Chart && cs) {
        showEmpty("rcaRadarEmpty", false);
        charts.push(new Chart(document.getElementById("rcaRadarChart"), {
          type: "radar",
          data: {
            labels: ["Technical (30%)", "Communication (25%)", "Problem Solving (20%)", "Confidence (15%)", "Relevance (10%)"],
            datasets: [{
              label: "Score",
              data: [cs.technical_knowledge || 0, cs.communication_skills || 0, cs.problem_solving || 0, cs.confidence_professionalism ?? 0, cs.answer_relevance || 0],
              backgroundColor: "rgba(37, 99, 235, 0.18)",
              borderColor: "#2563EB",
              borderWidth: 2,
            }],
          },
          options: { responsive: true, maintainAspectRatio: false, scales: { r: { beginAtZero: true, max: 100 } }, plugins: { legend: { display: false } } },
        }));
      } else {
        showEmpty("rcaRadarEmpty", true);
      }

      const series = (prog && prog.trend_series) || [];
      if (window.Chart && series.length >= 2) {
        showEmpty("rcaTrendEmpty", false);
        charts.push(new Chart(document.getElementById("rcaTrendChart"), {
          type: "line",
          data: {
            labels: series.map(s => s.label),
            datasets: [
              { label: "Overall", data: series.map(s => s.overall_score), borderColor: "#2563EB", borderWidth: 2.5, tension: 0.3 },
              { label: "Technical", data: series.map(s => s.technical_knowledge), borderColor: "#10B981", tension: 0.3 },
              { label: "Communication", data: series.map(s => s.communication), borderColor: "#0EA5E9", tension: 0.3 },
            ],
          },
          options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 100 } } },
        }));
      } else {
        showEmpty("rcaTrendEmpty", true);
      }

      const swEl = document.getElementById("rca-sw-body");
      if (swEl) {
        const sHtml = (data.strengths || []).map(x => `<div class="p-3 rounded-xl bg-emerald-50 border border-emerald-200"><div class="flex justify-between font-bold text-emerald-800"><span>Strength: ${esc(x.area)}</span><span>${x.score}/100</span></div><p class="text-[11px] text-emerald-900 mt-0.5">${esc(x.explanation)}</p></div>`).join("");
        const wHtml = (data.weaknesses || []).map(x => `<div class="p-3 rounded-xl bg-amber-50 border border-amber-200"><div class="flex justify-between font-bold text-amber-800"><span>Needs Focus: ${esc(x.area)}</span><span>${x.score}/100</span></div><p class="text-[11px] text-amber-900 mt-0.5">${esc(x.explanation)}</p></div>`).join("");
        swEl.innerHTML = (sHtml + wHtml) || `<p class="text-muted">No completed evaluated mock interviews for this candidate yet.</p>`;
      }

      const recsEl = document.getElementById("rca-recs-body");
      if (recsEl) {
        const items = [...((data.technical && data.technical.misunderstood_concepts) || []), ...(data.recommendations || [])];
        recsEl.innerHTML = items.length ? items.map(x => `<li>${esc(x)}</li>`).join("") : `<li class="list-none -ml-4 text-muted">No evaluation data available yet.</li>`;
      }

      const qList = data.question_evaluations || [];
      const qCount = document.getElementById("rca-q-count");
      if (qCount) qCount.textContent = `${qList.length} ${qList.length === 1 ? "question" : "questions"}`;
      const qTbody = document.getElementById("rca-q-tbody");
      if (qTbody) {
        qTbody.innerHTML = qList.length ? qList.map(q => `
          <tr class="hover:bg-slate-50">
            <td class="py-3 px-4 font-bold text-primary">Q${q.question_number}</td>
            <td class="py-3 px-4 text-text">${esc(q.question_text)}</td>
            <td class="py-3 px-4 text-slate-700">${esc(q.related_skill)}</td>
            <td class="py-3 px-4 font-bold text-text">${q.score_out_of_10}/10</td>
            <td class="py-3 px-4"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${statusBadge(q.evaluation_status)}">${esc(q.evaluation_status)}</span></td>
          </tr>
        `).join("") : `<tr><td colspan="5" class="py-8 text-center text-muted">No evaluated questions for this candidate yet.</td></tr>`;
      }

      const hist = data.recent_history || [];
      const hTbody = document.getElementById("rca-history-tbody");
      if (hTbody) {
        hTbody.innerHTML = hist.length ? hist.map(h => `
          <tr class="hover:bg-slate-50">
            <td class="py-3 px-4 text-muted">${h.date ? new Date(h.date).toLocaleDateString() : "—"}</td>
            <td class="py-3 px-4 font-semibold text-text">${esc(h.role_title)}</td>
            <td class="py-3 px-4 capitalize text-slate-700">${esc(h.category)}</td>
            <td class="py-3 px-4 text-slate-700">${esc(h.difficulty)}</td>
            <td class="py-3 px-4 font-bold text-primary">${h.overall_score}/100</td>
            <td class="py-3 px-4"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-blue-50 text-primary">${esc(h.rating)}</span></td>
          </tr>
        `).join("") : `<tr><td colspan="6" class="py-8 text-center text-muted">No completed interviews for this candidate yet.</td></tr>`;
      }
    } catch (e) {
      showErr("Network error loading candidate analytics: " + e.message);
    }
  }

  async function init() {
    if (!token) { showErr("Please sign in as a Recruiter or Admin to view candidate analytics."); return; }
    try {
      const res = await fetch("/api/v1/users/candidates?limit=100", { headers: { "Authorization": `Bearer ${token}` } });
      if (!res.ok) {
        const e = await res.json().catch(() => ({}));
        showErr(e.detail || "Recruiter or Admin permission required.");
        return;
      }
      const candidates = await res.json();
      if (!selectEl) return;
      if (!candidates.length) {
        selectEl.innerHTML = `<option value="">No active candidates</option>`;
        return;
      }
      selectEl.innerHTML = candidates.map(c => `<option value="${esc(c.id)}">${esc(c.full_name || c.email)} (${esc(c.email)})</option>`).join("");

      const urlId = new URLSearchParams(window.location.search).get("candidate_id");
      const chosen = (urlId && candidates.some(c => c.id === urlId)) ? urlId : candidates[0].id;
      selectEl.value = chosen;
      selectEl.onchange = () => {
        const newUrl = new URL(window.location.href);
        newUrl.searchParams.set("candidate_id", selectEl.value);
        window.history.replaceState({}, "", newUrl);
        loadCandidateAnalytics(selectEl.value);
      };
      await loadCandidateAnalytics(chosen);
    } catch (e) {
      showErr("Network error loading candidates: " + e.message);
    }
  }

  init();
});
</script>
"""


RECRUITER_COMPARISON_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_token");
  const jobSelect = document.getElementById("cmp-job-select");
  if (!jobSelect || !token) return;

  const pickerEl = document.getElementById("cmp-applicants-picker");
  const countEl = document.getElementById("cmp-selected-count");
  const runBtn = document.getElementById("cmp-run-btn");
  const pdfBtn = document.getElementById("cmp-export-pdf-btn");
  const msgEl = document.getElementById("cmp-msg-banner");
  const resContainer = document.getElementById("cmp-results-container");
  const summaryBox = document.getElementById("cmp-summary-box");
  const tableEl = document.getElementById("cmp-table");
  const discEl = document.getElementById("cmp-disclaimer");

  let selectedIds = [];
  let cmpChart = null;

  function esc(v) {
    return String(v ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }

  function showMsg(txt, isErr = false) {
    if (!msgEl) return;
    msgEl.textContent = txt;
    msgEl.className = "p-3 rounded-xl border text-xs font-medium " +
      (isErr ? "bg-red-50 border-red-200 text-red-700" : "bg-emerald-50 border-emerald-200 text-emerald-700");
    msgEl.classList.remove("hidden");
  }

  function updateCount() {
    if (countEl) countEl.textContent = `${selectedIds.length} / 4 candidate(s) selected`;
  }

  async function loadApplicantsForJob(jobId) {
    selectedIds = [];
    updateCount();
    if (resContainer) resContainer.classList.add("hidden");
    if (pdfBtn) pdfBtn.classList.add("hidden");
    if (!pickerEl) return;
    if (!jobId) { pickerEl.innerHTML = ""; return; }

    pickerEl.innerHTML = `<span class="text-muted">Loading applicants…</span>`;
    const r = await fetch(`/api/v1/jobs/${encodeURIComponent(jobId)}/applicants`, { headers: { "Authorization": `Bearer ${token}` } });
    if (!r.ok) { pickerEl.innerHTML = `<span class="text-red-600">Unable to load applicants.</span>`; return; }
    const data = await r.json();
    const apps = data.applicants || [];
    if (!apps.length) {
      pickerEl.innerHTML = `<span class="text-muted italic">No candidates have applied to this job yet.</span>`;
      return;
    }

    pickerEl.innerHTML = apps.map(a => `
      <label class="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-border bg-slate-50 cursor-pointer hover:border-primary">
        <input type="checkbox" value="${esc(a.candidate_id)}" class="cmp-cand-cb rounded border-slate-300 text-primary" />
        <span class="font-semibold text-text">${esc(a.candidate_name)}</span>
        <span class="text-[10px] text-muted">(${a.compatibility_score}% • ${esc(a.current_stage)})</span>
      </label>
    `).join("");

    pickerEl.querySelectorAll(".cmp-cand-cb").forEach(cb => {
      cb.onchange = () => {
        if (cb.checked) {
          if (selectedIds.length >= 4) {
            cb.checked = false;
            showMsg("You can compare at most 4 candidates at a time.", true);
            return;
          }
          if (!selectedIds.includes(cb.value)) selectedIds.push(cb.value);
        } else {
          selectedIds = selectedIds.filter(id => id !== cb.value);
        }
        updateCount();
      };
    });
  }

  function renderComparison(data) {
    if (!resContainer || !tableEl) return;
    const cands = data.candidates || [];
    if (!cands.length) return;
    resContainer.classList.remove("hidden");
    if (pdfBtn) pdfBtn.classList.remove("hidden");

    if (summaryBox) summaryBox.innerHTML = `<span class="text-[10px] font-bold uppercase tracking-wider text-primary block mb-1">Evidence-Based Comparison Summary</span>${esc(data.comparison_summary || "")}`;
    if (discEl) discEl.textContent = data.disclaimer || "";

    const headerCols = cands.map(c => `<th class="py-3 px-4 min-w-[200px]"><div class="font-bold text-text">${esc(c.candidate_name)}</div><div class="text-[10px] text-muted font-normal">${esc(c.application_stage)}</div></th>`).join("");
    const row = (label, fn) => `<tr class="border-t border-border hover:bg-slate-50/50"><td class="py-2.5 px-4 font-bold text-slate-700 bg-slate-50 whitespace-nowrap">${label}</td>${cands.map(c => `<td class="py-2.5 px-4 align-top">${fn(c)}</td>`).join("")}</tr>`;
    const pills = (arr, cls, emptyTxt) => (arr && arr.length) ? `<div class="flex flex-wrap gap-1">${arr.map(x => `<span class="px-2 py-0.5 rounded text-[10px] font-semibold ${cls}">${esc(x)}</span>`).join("")}</div>` : `<span class="text-muted">${emptyTxt}</span>`;

    tableEl.innerHTML = `
      <thead><tr class="bg-slate-50 border-b border-border text-[11px] font-bold uppercase text-muted"><th class="py-3 px-4 w-44">Criteria</th>${headerCols}</tr></thead>
      <tbody>
        ${row("Compatibility Score", c => `<span class="font-extrabold text-primary">${c.compatibility_score}%</span>`)}
        ${row("ATS Resume Score", c => c.ats_score != null ? `<span class="font-bold text-emerald-700">${Math.round(c.ats_score)}/100</span>` : `<span class="text-muted italic">Not available</span>`)}
        ${row("Required Skills Matched", c => pills(c.matching_skills, "bg-emerald-50 text-emerald-700 border border-emerald-200", "None matched"))}
        ${row("Missing Skills", c => pills(c.missing_skills, "bg-red-50 text-red-700 border border-red-200", "None missing"))}
        ${row("Relevant Experience", c => c.experience_years != null ? `${c.experience_years} yrs (${esc(c.experience_level || "")})` : `<span class="text-muted italic">Not available</span>`)}
        ${row("Education", c => esc(c.education))}
        ${row("Projects", c => esc(c.projects_display))}
        ${row("Certifications", c => esc(c.certifications_display))}
        ${row("Technical Interview", c => c.technical_interview_score != null ? `<span class="font-bold text-text">${c.technical_interview_score}/100</span>` : `<span class="text-muted italic">Not available</span>`)}
        ${row("Communication", c => c.communication_score != null ? `<span class="font-bold text-text">${c.communication_score}/100</span>` : `<span class="text-muted italic">Not available</span>`)}
        ${row("Coding Assessment", () => `<span class="text-muted italic">Not available</span>`)}
        ${row("Action", c => (c.application_id && c.application_stage !== "Shortlisted" && c.application_stage !== "Selected" && c.application_stage !== "Rejected")
          ? `<button type="button" data-shortlist-app="${esc(c.application_id)}" class="px-3 py-1 rounded-lg bg-primary text-white text-[11px] font-semibold hover:bg-primary-hover">Shortlist</button>`
          : `<span class="text-[11px] font-semibold text-muted">${esc(c.application_stage)}</span>`)}
      </tbody>
    `;

    tableEl.querySelectorAll("button[data-shortlist-app]").forEach(btn => {
      btn.onclick = async () => {
        const sr = await fetch(`/api/v1/jobs/pipeline/${encodeURIComponent(btn.dataset.shortlistApp)}/stage`, {
          method: "PATCH",
          headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({ new_stage: "Shortlisted", note: "Shortlisted via Candidate Comparison Tool." }),
        });
        if (!sr.ok) { const e = await sr.json().catch(() => ({})); showMsg(e.detail || "Unable to shortlist.", true); return; }
        showMsg("Candidate shortlisted successfully.");
        runCompare();
      };
    });

    // Comparison Chart
    if (window.Chart) {
      if (cmpChart) cmpChart.destroy();
      const ctx = document.getElementById("cmpBarChart");
      cmpChart = new Chart(ctx, {
        type: "bar",
        data: {
          labels: cands.map(c => c.candidate_name),
          datasets: [
            { label: "Compatibility %", data: cands.map(c => c.compatibility_score || 0), backgroundColor: "#2563EB", borderRadius: 4 },
            { label: "ATS Score", data: cands.map(c => c.ats_score || 0), backgroundColor: "#10B981", borderRadius: 4 },
            { label: "Technical Interview", data: cands.map(c => c.technical_interview_score || 0), backgroundColor: "#8B5CF6", borderRadius: 4 },
            { label: "Communication", data: cands.map(c => c.communication_score || 0), backgroundColor: "#0EA5E9", borderRadius: 4 },
          ],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, max: 100 } } },
      });
    }
  }

  async function runCompare() {
    if (msgEl) msgEl.classList.add("hidden");
    const jid = jobSelect.value;
    if (!jid) { showMsg("Please select a job posting first.", true); return; }
    if (selectedIds.length < 1 || selectedIds.length > 4) { showMsg("Select between 1 and 4 candidates to compare.", true); return; }
    const r = await fetch(`/api/v1/jobs/${encodeURIComponent(jid)}/compare`, {
      method: "POST",
      headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ candidate_ids: selectedIds }),
    });
    if (!r.ok) { const e = await r.json().catch(() => ({})); showMsg(e.detail || "Comparison failed.", true); return; }
    renderComparison(await r.json());
  }

  if (runBtn) runBtn.onclick = runCompare;
  if (pdfBtn) {
    pdfBtn.onclick = async () => {
      const jid = jobSelect.value;
      if (!jid || !selectedIds.length) return;
      const r = await fetch(`/api/v1/jobs/${encodeURIComponent(jid)}/compare/export-pdf`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ candidate_ids: selectedIds }),
      });
      if (!r.ok) { showMsg("Failed to export comparison PDF.", true); return; }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "Candidate_Comparison_Report.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    };
  }

  // Load jobs list for dropdown
  (async () => {
    const r = await fetch("/api/v1/jobs");
    if (!r.ok) return;
    const jobs = await r.json();
    if (!jobs.length) {
      jobSelect.innerHTML = `<option value="">No active job postings</option>`;
      return;
    }
    jobSelect.innerHTML = `<option value="">Select a job posting…</option>` +
      jobs.map(j => `<option value="${esc(j.id)}">${esc(j.title)} — ${esc(j.company)}</option>`).join("");
    jobSelect.onchange = () => loadApplicantsForJob(jobSelect.value);
  })();
});
</script>
"""


RECRUITER_FEEDBACK_SCRIPT = """
<script>
document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("smarthire_access_token") || localStorage.getItem("access_token");
  const candidateSelect = document.getElementById("fb-candidate-select");
  const metaPill = document.getElementById("fb-meta-pill");
  const banner = document.getElementById("fb-msg-banner");
  const exportBtn = document.getElementById("fb-export-pdf-btn");
  const form = document.getElementById("fb-form");
  const submitBtn = document.getElementById("fb-submit-btn");
  const liveAvgEl = document.getElementById("fb-live-avg");
  const ratingBandEl = document.getElementById("fb-rating-band");
  const consolidatedBody = document.getElementById("fb-consolidated-body");
  const historyList = document.getElementById("fb-history-list");
  if (!candidateSelect || !form || !token) return;

  const esc = (s) => String(s || "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));

  const currentUser = (() => {
    try { return JSON.parse(localStorage.getItem("smarthire_user") || "{}"); } catch { return {}; }
  })();

  let candidates = [];
  let selectedEntry = null;

  const sliderPairs = [
    ["fb-score-technical", "fb-val-technical"],
    ["fb-score-communication", "fb-val-communication"],
    ["fb-score-problem", "fb-val-problem"],
    ["fb-score-domain", "fb-val-domain"],
    ["fb-score-project", "fb-val-project"],
  ];

  function updateLiveAverage() {
    let sum = 0;
    sliderPairs.forEach(([inputId, valId]) => {
      const inp = document.getElementById(inputId);
      const out = document.getElementById(valId);
      const v = Number(inp ? inp.value : 7);
      if (out) out.textContent = String(v);
      sum += v;
    });
    if (liveAvgEl) liveAvgEl.textContent = `Overall: ${(sum / 5).toFixed(1)} / 10`;
  }

  sliderPairs.forEach(([inputId]) => {
    const inp = document.getElementById(inputId);
    if (inp) inp.addEventListener("input", updateLiveAverage);
  });
  updateLiveAverage();

  function showBanner(msg, isError) {
    if (!banner) return;
    banner.textContent = msg;
    banner.className = "p-3 rounded-xl border text-xs font-medium " + (
      isError
        ? "bg-red-50 border-red-200 text-red-700"
        : "bg-emerald-50 border-emerald-200 text-emerald-700"
    );
    banner.classList.remove("hidden");
  }

  function hideBanner() {
    if (banner) banner.classList.add("hidden");
  }

  function splitList(raw) {
    return String(raw || "")
      .split(/[\\n,]+/)
      .map(s => s.trim())
      .filter(Boolean);
  }

  function recBadgeClass(rec) {
    if (rec === "Strong Hire") return "bg-emerald-100 text-emerald-800 border-emerald-200";
    if (rec === "Hire") return "bg-green-50 text-green-700 border-green-200";
    if (rec === "No Hire") return "bg-amber-50 text-amber-800 border-amber-200";
    if (rec === "Strong No Hire") return "bg-red-50 text-red-700 border-red-200";
    return "bg-slate-100 text-slate-700 border-slate-200";
  }

  function renderConsolidated(report) {
    if (!consolidatedBody) return;
    const total = report.total_submissions || 0;
    const band = report.rating_band || "No Feedback Yet";
    if (ratingBandEl) {
      ratingBandEl.textContent = band;
      ratingBandEl.className = "px-2.5 py-0.5 rounded-full font-semibold text-[11px] " + (
        report.consolidated_score == null
          ? "bg-slate-100 text-slate-600"
          : report.consolidated_score >= 7
          ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
          : report.consolidated_score >= 5.5
          ? "bg-amber-50 text-amber-700 border border-amber-200"
          : "bg-red-50 text-red-700 border border-red-200"
      );
    }

    if (total === 0) {
      consolidatedBody.innerHTML = `<div class="py-6 text-center text-muted">No interview feedback submitted yet for this candidate. Use the form to add the first independent evaluation.</div>`;
      return;
    }

    const cats = report.category_averages || {};
    const catHtml = Object.keys(cats).map(k => {
      const c = cats[k];
      const avg = c.average != null ? c.average : 0;
      const pct = Math.max(0, Math.min(100, avg * 10));
      return `
        <div class="space-y-1">
          <div class="flex items-center justify-between text-[11px]">
            <span class="font-medium text-text">${esc(c.label)}</span>
            <span class="font-bold text-indigo-700">${avg.toFixed(1)} / 10 <span class="text-muted font-normal">(min ${c.min}, max ${c.max})</span></span>
          </div>
          <div class="h-2 rounded-full bg-slate-100 overflow-hidden">
            <div class="h-full rounded-full bg-indigo-600" style="width:${pct}%"></div>
          </div>
        </div>
      `;
    }).join("");

    const recBd = report.recommendation_breakdown || {};
    const recPills = Object.entries(recBd)
      .filter(([, count]) => count > 0)
      .map(([label, count]) => `<span class="px-2 py-0.5 rounded-full border text-[10px] font-semibold ${recBadgeClass(label)}">${esc(label)}: ${count}</span>`)
      .join(" ");

    const strengths = (report.consolidated_strengths || [])
      .map(s => `<span class="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-medium">${esc(s)}</span>`)
      .join(" ") || `<span class="text-muted italic">None recorded</span>`;

    const improvements = (report.consolidated_improvement_areas || [])
      .map(s => `<span class="px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-medium">${esc(s)}</span>`)
      .join(" ") || `<span class="text-muted italic">None recorded</span>`;

    consolidatedBody.innerHTML = `
      <div class="grid grid-cols-3 gap-2.5 text-center">
        <div class="p-2.5 rounded-xl bg-indigo-50 border border-indigo-100">
          <div class="text-lg font-extrabold text-indigo-700">${report.consolidated_score != null ? report.consolidated_score.toFixed(1) : "—"}</div>
          <div class="text-[10px] text-indigo-600 font-semibold uppercase">Avg / 10</div>
        </div>
        <div class="p-2.5 rounded-xl bg-slate-50 border border-border">
          <div class="text-lg font-extrabold text-text">${total}</div>
          <div class="text-[10px] text-muted font-semibold uppercase">Reviews</div>
        </div>
        <div class="p-2.5 rounded-xl bg-slate-50 border border-border">
          <div class="text-lg font-extrabold text-text">${report.unique_interviewers || 0}</div>
          <div class="text-[10px] text-muted font-semibold uppercase">Interviewers</div>
        </div>
      </div>
      <div class="space-y-2.5 pt-1">${catHtml}</div>
      <div class="pt-1 flex flex-wrap gap-1.5 items-center">
        <span class="text-[10px] font-bold uppercase text-muted mr-1">Recommendations:</span>
        ${recPills}
      </div>
      <div class="space-y-1.5 pt-1">
        <div class="text-[10px] font-bold uppercase text-emerald-700">Consolidated Strengths</div>
        <div class="flex flex-wrap gap-1.5">${strengths}</div>
      </div>
      <div class="space-y-1.5">
        <div class="text-[10px] font-bold uppercase text-amber-700">Consolidated Improvement Areas</div>
        <div class="flex flex-wrap gap-1.5">${improvements}</div>
      </div>
    `;
  }

  function renderHistory(items) {
    if (!historyList) return;
    if (!items || !items.length) {
      historyList.innerHTML = `<p class="py-3 text-muted">No previous interview feedback recorded for this candidate.</p>`;
      return;
    }

    historyList.innerHTML = items.map(fb => {
      const sc = fb.scores || {};
      const dateStr = fb.created_at ? new Date(fb.created_at).toLocaleString() : "";
      const canDelete = currentUser.role === "admin" || fb.interviewer_id === currentUser.id;
      const strTags = (fb.strengths || []).map(s => `<span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px]">${esc(s)}</span>`).join(" ");
      const impTags = (fb.improvement_areas || []).map(s => `<span class="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px]">${esc(s)}</span>`).join(" ");

      return `
        <div class="p-4 rounded-xl border border-border bg-white space-y-2.5">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-bold text-text">${esc(fb.interviewer_name)}</span>
              <span class="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-semibold">${esc(fb.interview_round)}</span>
              <span class="px-2 py-0.5 rounded-full border text-[10px] font-semibold ${recBadgeClass(fb.recommendation)}">${esc(fb.recommendation)}</span>
            </div>
            <div class="flex items-center gap-2.5">
              <span class="px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-bold text-[11px]">${Number(fb.overall_score).toFixed(1)} / 10</span>
              <span class="text-[10px] text-muted">${esc(dateStr)}</span>
              ${canDelete ? `<button type="button" data-fb-del="${esc(fb.id)}" class="text-[10px] font-semibold text-red-600 hover:underline">Delete</button>` : ""}
            </div>
          </div>
          <div class="grid grid-cols-2 sm:grid-cols-5 gap-2 text-[10px]">
            <div class="p-2 rounded-lg bg-slate-50 border border-border">Tech: <strong>${sc.technical_knowledge}/10</strong></div>
            <div class="p-2 rounded-lg bg-slate-50 border border-border">Comm: <strong>${sc.communication}/10</strong></div>
            <div class="p-2 rounded-lg bg-slate-50 border border-border">Problem: <strong>${sc.problem_solving}/10</strong></div>
            <div class="p-2 rounded-lg bg-slate-50 border border-border">Domain: <strong>${sc.domain_knowledge}/10</strong></div>
            <div class="p-2 rounded-lg bg-slate-50 border border-border">Projects: <strong>${sc.project_understanding}/10</strong></div>
          </div>
          ${fb.observations ? `<p class="text-xs text-slate-700 leading-relaxed">${esc(fb.observations)}</p>` : ""}
          ${(strTags || impTags) ? `
            <div class="flex flex-wrap gap-3 pt-0.5">
              ${strTags ? `<div class="flex flex-wrap items-center gap-1"><span class="text-[10px] font-bold text-emerald-700">Strengths:</span>${strTags}</div>` : ""}
              ${impTags ? `<div class="flex flex-wrap items-center gap-1"><span class="text-[10px] font-bold text-amber-700">Improve:</span>${impTags}</div>` : ""}
            </div>
          ` : ""}
        </div>
      `;
    }).join("");

    historyList.querySelectorAll("[data-fb-del]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const id = btn.getAttribute("data-fb-del");
        if (!id || !confirm("Delete this feedback entry?")) return;
        const resp = await fetch(`/api/v1/feedback/${encodeURIComponent(id)}`, {
          method: "DELETE",
          headers: { "Authorization": `Bearer ${token}` },
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          showBanner(err.detail || "Unable to delete feedback.", true);
          return;
        }
        showBanner("Feedback entry deleted.", false);
        await loadCandidateFeedback();
      });
    });
  }

  async function loadCandidateFeedback() {
    hideBanner();
    const idx = candidateSelect.value;
    if (idx === "" || !candidates[Number(idx)]) {
      selectedEntry = null;
      if (exportBtn) exportBtn.classList.add("hidden");
      if (metaPill) metaPill.textContent = "Select a candidate";
      if (consolidatedBody) consolidatedBody.innerHTML = `<div class="py-6 text-center text-muted">Select a candidate to view consolidated feedback.</div>`;
      if (historyList) historyList.innerHTML = `<p class="py-3 text-muted">No candidate selected yet.</p>`;
      return;
    }

    selectedEntry = candidates[Number(idx)];
    const qs = selectedEntry.job_id ? `?job_id=${encodeURIComponent(selectedEntry.job_id)}` : "";
    const resp = await fetch(`/api/v1/feedback/candidate/${encodeURIComponent(selectedEntry.candidate_id)}${qs}`, {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      showBanner(err.detail || "Failed to load feedback report.", true);
      if (exportBtn) exportBtn.classList.add("hidden");
      return;
    }
    const report = await resp.json();
    if (metaPill) {
      metaPill.textContent = `${report.total_submissions} review(s) • ${report.unique_interviewers} interviewer(s)`;
    }
    if (exportBtn) exportBtn.classList.remove("hidden");
    renderConsolidated(report);
    renderHistory(report.previous_feedback || []);
  }

  async function loadAuthorizedCandidates() {
    const resp = await fetch("/api/v1/feedback/candidates", {
      headers: { "Authorization": `Bearer ${token}` },
    });
    if (!resp.ok) {
      candidateSelect.innerHTML = `<option value="">Unable to load candidates</option>`;
      return;
    }
    const data = await resp.json();
    candidates = data.candidates || [];
    if (!candidates.length) {
      candidateSelect.innerHTML = `<option value="">No applicants in your job postings yet</option>`;
      return;
    }
    candidateSelect.innerHTML =
      `<option value="">-- Select candidate &amp; job --</option>` +
      candidates.map((c, i) => {
        const badge = c.feedback_count > 0 ? ` (${c.feedback_count} review${c.feedback_count === 1 ? "" : "s"}, avg ${c.average_score}/10)` : "";
        return `<option value="${i}">${esc(c.candidate_name)} — ${esc(c.job_title)}${esc(badge)}</option>`;
      }).join("");
  }

  candidateSelect.addEventListener("change", loadCandidateFeedback);

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedEntry) {
      showBanner("Please select a candidate before submitting feedback.", true);
      return;
    }
    submitBtn.disabled = true;
    submitBtn.textContent = "Submitting…";
    try {
      const payload = {
        candidate_id: selectedEntry.candidate_id,
        job_id: selectedEntry.job_id || null,
        application_id: selectedEntry.application_id || null,
        interview_round: (document.getElementById("fb-round").value || "Technical Round").trim(),
        recommendation: document.getElementById("fb-recommendation").value,
        technical_knowledge: Number(document.getElementById("fb-score-technical").value),
        communication: Number(document.getElementById("fb-score-communication").value),
        problem_solving: Number(document.getElementById("fb-score-problem").value),
        domain_knowledge: Number(document.getElementById("fb-score-domain").value),
        project_understanding: Number(document.getElementById("fb-score-project").value),
        observations: (document.getElementById("fb-observations").value || "").trim(),
        strengths: splitList(document.getElementById("fb-strengths").value),
        improvement_areas: splitList(document.getElementById("fb-improvements").value),
      };
      const resp = await fetch("/api/v1/feedback", {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        showBanner(err.detail || "Failed to submit feedback.", true);
        return;
      }
      document.getElementById("fb-observations").value = "";
      document.getElementById("fb-strengths").value = "";
      document.getElementById("fb-improvements").value = "";
      showBanner("Interview feedback saved and consolidated report updated.", false);
      const prevIdx = candidateSelect.value;
      await loadAuthorizedCandidates();
      candidateSelect.value = prevIdx;
      await loadCandidateFeedback();
    } catch (err) {
      showBanner("Network error submitting feedback: " + err.message, true);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit Independent Feedback";
    }
  });

  if (exportBtn) {
    exportBtn.addEventListener("click", async () => {
      if (!selectedEntry) return;
      exportBtn.disabled = true;
      try {
        const qs = selectedEntry.job_id ? `?job_id=${encodeURIComponent(selectedEntry.job_id)}` : "";
        const resp = await fetch(`/api/v1/feedback/candidate/${encodeURIComponent(selectedEntry.candidate_id)}/export-pdf${qs}`, {
          headers: { "Authorization": `Bearer ${token}` },
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          showBanner(err.detail || "Failed to export PDF.", true);
          return;
        }
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `Feedback_Report_${(selectedEntry.candidate_name || "Candidate").replace(/[^a-zA-Z0-9_-]/g, "_")}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      } finally {
        exportBtn.disabled = false;
      }
    });
  }

  loadAuthorizedCandidates();
});
</script>
"""


@router.get("/recruiter-candidate-management", response_class=HTMLResponse, summary="Recruiter Candidate Management")
def serve_recruiter_candidate_management():
    return HTMLResponse(load_stitch_page("smarthire_ai_recruiter_candidate_management", extra_script=DASHBOARD_SCRIPT + RECRUITER_CANDIDATE_MANAGEMENT_SCRIPT + RECRUITER_COMPARISON_SCRIPT + RECRUITER_FEEDBACK_SCRIPT))


@router.get("/recruiter-candidate-analytics", response_class=HTMLResponse, summary="Recruiter Candidate Analytics")
def serve_recruiter_candidate_analytics():
    return HTMLResponse(load_stitch_page("smarthire_ai_recruiter_candidate_analytics", extra_script=DASHBOARD_SCRIPT + RECRUITER_CANDIDATE_ANALYTICS_SCRIPT))
