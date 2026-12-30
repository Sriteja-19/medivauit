from fastapi import APIRouter

from app.api.v1.endpoints import (
    assistant,
    auth,
    caregivers,
    consents,
    emergency,
    extraction,
    health,
    hospitals,
    insurance,
    operations,
    patients,
    records,
    search,
    subscriptions,
)

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(patients.router)
router.include_router(records.router)
router.include_router(hospitals.router)
router.include_router(consents.router)
router.include_router(caregivers.router)
router.include_router(emergency.router)
router.include_router(extraction.router)
router.include_router(search.router)

router.include_router(assistant.router)
router.include_router(insurance.router)
router.include_router(subscriptions.router)
router.include_router(operations.router)
