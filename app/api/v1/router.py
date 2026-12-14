"""Aggregate API v1 routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    health,
    infrastructure_storage,
    marketing_team_member_activities,
    marketing_team_member_activity_types,
    marketing_team_member_audit_logs,
    marketing_team_member_calendar,
    marketing_team_member_categories,
    marketing_team_member_events,
    marketing_team_member_filters,
    marketing_team_member_holidays,
    marketing_team_member_metrics,
    marketing_team_member_notes,
    marketing_team_member_profile,
    marketing_team_member_social_posts,
    marketing_team_member_users,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(marketing_team_member_profile.router)
api_v1_router.include_router(marketing_team_member_holidays.router)
api_v1_router.include_router(marketing_team_member_categories.router)
api_v1_router.include_router(marketing_team_member_activity_types.router)
api_v1_router.include_router(marketing_team_member_activities.router)
api_v1_router.include_router(marketing_team_member_audit_logs.router)
api_v1_router.include_router(marketing_team_member_events.router)
api_v1_router.include_router(marketing_team_member_filters.router)
api_v1_router.include_router(marketing_team_member_metrics.router)
api_v1_router.include_router(marketing_team_member_calendar.router)
api_v1_router.include_router(marketing_team_member_notes.router)
api_v1_router.include_router(marketing_team_member_social_posts.router)
api_v1_router.include_router(marketing_team_member_users.router)
api_v1_router.include_router(infrastructure_storage.router)
