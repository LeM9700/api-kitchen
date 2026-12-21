from fastapi import APIRouter, Depends, Request

from app.core.http.deps import require_role, require_tenant_slug
from app.core.http.limiter import limiter
from app.modules.auth.schemas import TokenResponse
from app.modules.customer import service
from app.modules.customer.schemas import (
    CustomerDataExportOut,
    CustomerDeleteRequest,
    CustomerOut,
    CustomerPhoneRegisterRequest,
    CustomerPhoneStartRequest,
    CustomerPhoneVerifyRequest,
    CustomerRegisterRequest,
    CustomerUpdateRequest,
)

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=201)
@limiter.limit("5/minute")
async def register(
    request: Request,
    body: CustomerRegisterRequest,
):
    tenant_slug = require_tenant_slug(request)
    arq_pool = getattr(request.app.state, "arq_pool", None)
    _, access, refresh, session_id = await service.register(tenant_slug, body, arq_pool=arq_pool)
    return TokenResponse(access_token=access, refresh_token=refresh, session_id=session_id)


@router.post("/phone/start", status_code=202)
@limiter.limit("5/minute")
async def start_phone_auth(
    request: Request,
    body: CustomerPhoneStartRequest,
):
    tenant_slug = require_tenant_slug(request)
    arq_pool = getattr(request.app.state, "arq_pool", None)
    return await service.start_phone_auth(tenant_slug, body, arq_pool=arq_pool)


@router.post("/register-phone", status_code=202)
@limiter.limit("5/minute")
async def register_phone(
    request: Request,
    body: CustomerPhoneRegisterRequest,
):
    tenant_slug = require_tenant_slug(request)
    arq_pool = getattr(request.app.state, "arq_pool", None)
    return await service.register_phone(tenant_slug, body, arq_pool=arq_pool)


@router.post("/phone/verify", response_model=TokenResponse)
@limiter.limit("10/minute")
async def verify_phone_auth(
    request: Request,
    body: CustomerPhoneVerifyRequest,
):
    tenant_slug = require_tenant_slug(request)
    _, access, refresh, session_id = await service.verify_phone_auth(tenant_slug, body)
    return TokenResponse(access_token=access, refresh_token=refresh, session_id=session_id)


@router.get("/me", response_model=CustomerOut)
async def get_me(current_user: dict = Depends(require_role("customer"))):
    return await service.get_profile(int(current_user["id"]), current_user["tenant_slug"])


@router.get("/me/export", response_model=CustomerDataExportOut)
@limiter.limit("5/minute")
async def export_me(request: Request, current_user: dict = Depends(require_role("customer"))):
    """Exporte les donnees personnelles du client (profil + commandes).

    [RGPD] Droit a la portabilite des donnees -- voir PRIVACY.md pour le
    perimetre couvert. Rate-limite car potentiellement couteux (requete
    commandes) et non destine a un usage frequent/automatise.
    """
    return await service.export_my_data(int(current_user["id"]), current_user["tenant_slug"])


@router.patch("/me", response_model=CustomerOut)
async def update_me(
    body: CustomerUpdateRequest,
    current_user: dict = Depends(require_role("customer")),
):
    return await service.update_profile(int(current_user["id"]), current_user["tenant_slug"], body)


@router.delete("/me", status_code=204)
async def delete_me(
    request: Request,
    body: CustomerDeleteRequest,
    current_user: dict = Depends(require_role("customer")),
):
    redis = getattr(request.app.state, "arq_pool", None)
    await service.delete_account(
        int(current_user["id"]),
        current_user["tenant_slug"],
        body.password,
        redis=redis,
    )
