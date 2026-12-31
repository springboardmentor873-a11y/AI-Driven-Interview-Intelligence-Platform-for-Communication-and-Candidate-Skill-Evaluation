import csv
import io
import textwrap
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.interview import InterviewSession
from app.models.job import JobApplication, JobPosting
from app.models.session import UserSession
from app.models.user import AccountStatus, User, UserRole


def _to_utc_date(dt: Optional[datetime]) -> Optional[date]:
    if dt is None:
        return None
    if isinstance(dt, date) and not isinstance(dt, datetime):
        return dt
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).date()
    return dt.date()


def _bucket_key(d: date, granularity: str) -> str:
    if granularity == "monthly":
        return f"{d.year:04d}-{d.month:02d}"
    if granularity == "weekly":
        iso_year, iso_week, _ = d.isocalendar()
        return f"{iso_year:04d}-W{iso_week:02d}"
    return d.isoformat()


def _generate_buckets(start_d: date, end_d: date, granularity: str) -> List[str]:
    keys: List[str] = []
    seen = set()
    cur = start_d
    while cur <= end_d:
        k = _bucket_key(cur, granularity)
        if k not in seen:
            seen.add(k)
            keys.append(k)
        cur += timedelta(days=1)
    return keys


def _pct_change(current: int, previous: int) -> Optional[float]:
    if previous <= 0:
        return None
    return round(((current - previous) / previous) * 100.0, 1)


def _pdf_escape(text: str) -> str:
    safe = (
        str(text or "")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2022", "*")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
    )
    safe = safe.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class PlatformAnalyticsService:
    """
    Computes real, database-backed platform analytics for SmartHire AI administrators.
    Never generates dummy or fabricated statistics.
    """

    @classmethod
    def build_platform_analytics(
        cls,
        db: Session,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        granularity: str = "daily",
    ) -> Dict[str, Any]:
        gran = (granularity or "daily").strip().lower()
        if gran not in ("daily", "weekly", "monthly"):
            gran = "daily"

        today = datetime.now(timezone.utc).date()
        end_d = end_date or today
        start_d = start_date or (end_d - timedelta(days=29))
        if start_d > end_d:
            start_d, end_d = end_d, start_d

        span_days = (end_d - start_d).days + 1
        prev_end = start_d - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span_days - 1)

        # Load real database rows (lightweight projections)
        users = db.query(User.id, User.role, User.account_status, User.created_at).all()
        jobs = db.query(JobPosting.id, JobPosting.is_active, JobPosting.created_at).all()
        apps = db.query(JobApplication.id, JobApplication.status, JobApplication.applied_at).all()
        interviews = db.query(
            InterviewSession.id,
            InterviewSession.status,
            InterviewSession.completed_at,
            InterviewSession.created_at,
        ).all()
        sessions = db.query(UserSession.id, UserSession.user_id, UserSession.created_at).all()

        # All-time KPI counts
        total_users = len(users)
        total_candidates = sum(1 for u in users if str(u.role).lower() == UserRole.CANDIDATE.value)
        total_recruiters = sum(1 for u in users if str(u.role).lower() == UserRole.RECRUITER.value)
        total_admins = sum(1 for u in users if str(u.role).lower() == UserRole.ADMIN.value)
        active_users = sum(1 for u in users if str(u.account_status).lower() == AccountStatus.ACTIVE.value)

        total_jobs = len(jobs)
        active_jobs = sum(1 for j in jobs if bool(j.is_active))
        total_apps = len(apps)

        completed_mock_rows = [
            iv for iv in interviews if str(iv.status or "").lower() == "completed"
        ]
        completed_recruiter_rows = [
            a for a in apps if str(a.status or "") in ("Interview Completed", "Selected")
        ]

        # Prepare time-series buckets
        buckets = _generate_buckets(start_d, end_d, gran)
        reg_map = {b: 0 for b in buckets}
        job_map = {b: 0 for b in buckets}
        app_map = {b: 0 for b in buckets}
        mock_map = {b: 0 for b in buckets}
        rec_iv_map = {b: 0 for b in buckets}
        act_map = {b: 0 for b in buckets}

        def count_window(dates_list: List[Optional[date]], target_map: Optional[Dict[str, int]] = None) -> Tuple[int, int]:
            cur_c = 0
            prev_c = 0
            for d in dates_list:
                if d is None:
                    continue
                if start_d <= d <= end_d:
                    cur_c += 1
                    if target_map is not None:
                        k = _bucket_key(d, gran)
                        if k in target_map:
                            target_map[k] += 1
                elif prev_start <= d <= prev_end:
                    prev_c += 1
            return cur_c, prev_c

        new_reg_cur, new_reg_prev = count_window([_to_utc_date(u.created_at) for u in users], reg_map)
        jobs_cur, jobs_prev = count_window([_to_utc_date(j.created_at) for j in jobs], job_map)
        apps_cur, apps_prev = count_window([_to_utc_date(a.applied_at) for a in apps], app_map)
        mock_cur, mock_prev = count_window(
            [_to_utc_date(iv.completed_at or iv.created_at) for iv in completed_mock_rows], mock_map
        )
        rec_iv_cur, rec_iv_prev = count_window(
            [_to_utc_date(a.applied_at) for a in completed_recruiter_rows], rec_iv_map
        )
        act_cur, act_prev = count_window([_to_utc_date(s.created_at) for s in sessions], act_map)

        return {
            "filters": {
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "previous_start_date": prev_start.isoformat(),
                "previous_end_date": prev_end.isoformat(),
                "granularity": gran,
                "days_in_period": span_days,
            },
            "kpis": {
                "total_users": total_users,
                "total_candidates": total_candidates,
                "total_recruiters": total_recruiters,
                "total_admins": total_admins,
                "active_users": active_users,
                "new_registrations": new_reg_cur,
                "total_job_postings": total_jobs,
                "active_job_postings": active_jobs,
                "total_applications": total_apps,
                "total_completed_mock_interviews": len(completed_mock_rows),
                "total_completed_recruiter_interviews": len(completed_recruiter_rows),
            },
            "period_changes": {
                "registrations": {
                    "current": new_reg_cur,
                    "previous": new_reg_prev,
                    "change_pct": _pct_change(new_reg_cur, new_reg_prev),
                },
                "job_postings": {
                    "current": jobs_cur,
                    "previous": jobs_prev,
                    "change_pct": _pct_change(jobs_cur, jobs_prev),
                },
                "applications": {
                    "current": apps_cur,
                    "previous": apps_prev,
                    "change_pct": _pct_change(apps_cur, apps_prev),
                },
                "completed_mock_interviews": {
                    "current": mock_cur,
                    "previous": mock_prev,
                    "change_pct": _pct_change(mock_cur, mock_prev),
                },
                "completed_recruiter_interviews": {
                    "current": rec_iv_cur,
                    "previous": rec_iv_prev,
                    "change_pct": _pct_change(rec_iv_cur, rec_iv_prev),
                },
                "user_activity_sessions": {
                    "current": act_cur,
                    "previous": act_prev,
                    "change_pct": _pct_change(act_cur, act_prev),
                },
            },
            "role_distribution": {
                "candidates": total_candidates,
                "recruiters": total_recruiters,
                "admins": total_admins,
            },
            "trends": {
                "labels": buckets,
                "user_registrations": [reg_map[b] for b in buckets],
                "job_postings": [job_map[b] for b in buckets],
                "applications": [app_map[b] for b in buckets],
                "mock_interviews_completed": [mock_map[b] for b in buckets],
                "recruiter_interviews_completed": [rec_iv_map[b] for b in buckets],
                "user_activity": [act_map[b] for b in buckets],
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def build_analytics_csv(report: Dict[str, Any]) -> str:
        buf = io.StringIO()
        w = csv.writer(buf)
        flt = report["filters"]
        k = report["kpis"]
        pc = report["period_changes"]

        w.writerow(["SmartHire AI - Platform Analytics Report"])
        w.writerow(["Date Range", f"{flt['start_date']} to {flt['end_date']}"])
        w.writerow(["Granularity", flt["granularity"]])
        w.writerow(["Generated At (UTC)", report["generated_at"]])
        w.writerow([])

        w.writerow(["Metric", "Value"])
        for label, val in [
            ("Total Registered Users", k["total_users"]),
            ("Total Candidates", k["total_candidates"]),
            ("Total Recruiters", k["total_recruiters"]),
            ("Total Administrators", k["total_admins"]),
            ("Active Users", k["active_users"]),
            ("New Registrations (Selected Period)", k["new_registrations"]),
            ("Total Job Postings", k["total_job_postings"]),
            ("Active Job Postings", k["active_job_postings"]),
            ("Total Applications", k["total_applications"]),
            ("Total Completed Mock Interviews", k["total_completed_mock_interviews"]),
            ("Total Completed Recruiter Interviews", k["total_completed_recruiter_interviews"]),
        ]:
            w.writerow([label, val])
        w.writerow([])

        w.writerow(["Period Comparison", "Current Period", "Previous Period", "Change %"])
        for key, item in pc.items():
            pct_str = f"{item['change_pct']}%" if item["change_pct"] is not None else "N/A"
            w.writerow([key.replace("_", " ").title(), item["current"], item["previous"], pct_str])
        w.writerow([])

        t = report["trends"]
        w.writerow(["Period Bucket", "Registrations", "Job Postings", "Applications", "Mock Interviews", "Recruiter Interviews", "Activity Sessions"])
        for i, lbl in enumerate(t["labels"]):
            w.writerow([
                lbl,
                t["user_registrations"][i],
                t["job_postings"][i],
                t["applications"][i],
                t["mock_interviews_completed"][i],
                t["recruiter_interviews_completed"][i],
                t["user_activity"][i],
            ])
        return buf.getvalue()

    @staticmethod
    def build_analytics_pdf(report: Dict[str, Any]) -> bytes:
        flt = report["filters"]
        k = report["kpis"]
        pc = report["period_changes"]
        lines: List[Tuple[str, int, bool]] = []

        def add(txt: str, size: int = 9, bold: bool = False, width: int = 92):
            if not txt:
                lines.append(("", size, bold))
                return
            for part in textwrap.wrap(str(txt), width=width) or [str(txt)]:
                lines.append((part, size, bold))

        add("SMARTHIRE AI - PLATFORM ANALYTICS REPORT", size=14, bold=True, width=62)
        add(f"Period: {flt['start_date']} to {flt['end_date']} | Granularity: {flt['granularity'].title()}", size=9)
        add(f"Previous Period: {flt['previous_start_date']} to {flt['previous_end_date']}", size=8)
        add(f"Generated: {report['generated_at'][:19].replace('T', ' ')} UTC", size=8)
        add("")

        add("PLATFORM KPI SUMMARY (ACTUAL DATABASE COUNTS)", size=11, bold=True)
        for label, val in [
            ("Total Registered Users", k["total_users"]),
            ("Total Candidates", k["total_candidates"]),
            ("Total Recruiters", k["total_recruiters"]),
            ("Total Administrators", k["total_admins"]),
            ("Active Users", k["active_users"]),
            ("New Registrations (Selected Period)", k["new_registrations"]),
            ("Total Job Postings", k["total_job_postings"]),
            ("Active Job Postings", k["active_job_postings"]),
            ("Total Applications", k["total_applications"]),
            ("Completed Mock Interviews", k["total_completed_mock_interviews"]),
            ("Completed Recruiter Interviews", k["total_completed_recruiter_interviews"]),
        ]:
            add(f"- {label}: {val}", size=9)
        add("")

        add("PERIOD-OVER-PERIOD CHANGES", size=11, bold=True)
        for key, item in pc.items():
            pct = f"{item['change_pct']:+.1f}%" if item["change_pct"] is not None else "N/A (no prior period baseline)"
            add(f"- {key.replace('_', ' ').title()}: {item['current']} vs {item['previous']} ({pct})", size=9)

        # Build zero-dependency PDF 1.4
        page_height = 792
        margin_top = 744
        margin_bottom = 48
        pages_streams: List[str] = []
        cmds: List[str] = []
        y = margin_top
        for text, size, bold in lines:
            leading = size + 4
            if y - leading < margin_bottom:
                pages_streams.append("\n".join(cmds))
                cmds = []
                y = margin_top
            if text:
                font = "/F2" if bold else "/F1"
                cmds.append(f"BT {font} {size} Tf 48 {y} Td ({_pdf_escape(text)}) Tj ET")
            y -= leading
        if cmds or not pages_streams:
            pages_streams.append("\n".join(cmds))

        objs: List[bytes] = [
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
            f"2 0 obj\n<< /Type /Pages /Kids [{' '.join(f'{5+i*2} 0 R' for i in range(len(pages_streams)))}] /Count {len(pages_streams)} >>\nendobj\n".encode("latin-1"),
            b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
        ]
        for i, stream_str in enumerate(pages_streams):
            pn = 5 + i * 2
            cn = pn + 1
            sb = stream_str.encode("latin-1", "replace")
            objs.append(
                f"{pn} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 {page_height}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cn} 0 R >>\nendobj\n".encode("latin-1")
            )
            objs.append(
                f"{cn} 0 obj\n<< /Length {len(sb)} >>\nstream\n".encode("latin-1") + sb + b"\nendstream\nendobj\n"
            )

        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for o in objs:
            offsets.append(len(out))
            out.extend(o)
        xref = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
        out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1"))
        return bytes(out)
