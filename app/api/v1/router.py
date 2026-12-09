"""Aggregate API v1 routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    infrastructure_storage,
    marketing_team_member_activities,
    marketing_team_member_calendar,
    marketing_team_member_categories,
    marketing_team_member_events,
    marketing_team_member_holidays,
    marketing_team_member_profile,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(infrastructure_storage.router)
api_v1_router.include_router(marketing_team_member_profile.router)
api_v1_router.include_router(marketing_team_member_holidays.router)
api_v1_router.include_router(marketing_team_member_categories.router)
api_v1_router.include_router(marketing_team_member_activities.router)
api_v1_router.include_router(marketing_team_member_events.router)
api_v1_router.include_router(marketing_team_member_calendar.router)