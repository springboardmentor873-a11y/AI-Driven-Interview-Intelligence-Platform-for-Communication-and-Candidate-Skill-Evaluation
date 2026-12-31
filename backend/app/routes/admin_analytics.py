from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.database import get_db
from app.models.user import User
from app.services.platform_analytics_service import PlatformAnalyticsService

router = APIRouter(prefix="/admin/analytics", tags=["Admin Platform Analytics"])


@router.get("", summary="Get Real-Time Platform Analytics (Admin Only)")
def get_platform_analytics(
    start_date: Optional[date] = Query(default=None, description="Start date YYYY-MM-DD"),
    end_date: Optional[date] = Query(default=None, description="End date YYYY-MM-DD"),
    granularity: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return PlatformAnalyticsService.build_platform_analytics(
        db=db,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
    )


@router.get("/export-csv", summary="Download Platform Analytics Report (CSV)")
def export_platform_analytics_csv(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    granularity: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    report = PlatformAnalyticsService.build_platform_analytics(
        db=db, start_date=start_date, end_date=end_date, granularity=granularity
    )
    csv_text = PlatformAnalyticsService.build_analytics_csv(report)
    fname = f"SmartHire_Platform_Analytics_{report['filters']['start_date']}_to_{report['filters']['end_date']}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/export-pdf", summary="Download Platform Analytics Report (PDF)")
def export_platform_analytics_pdf(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    granularity: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    report = PlatformAnalyticsService.build_platform_analytics(
        db=db, start_date=start_date, end_date=end_date, granularity=granularity
    )
    pdf_bytes = PlatformAnalyticsService.build_analytics_pdf(report)
    fname = f"SmartHire_Platform_Analytics_{report['filters']['start_date']}_to_{report['filters']['end_date']}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{fname}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
