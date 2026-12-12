from fastapi import APIRouter, Depends, Query

from app.dependency.auth_dependency import (
    get_current_user,
    get_admin_user
)

from app.controllers.user_controller import (
   get_all_users_controller,
   get_my_profile_controller,
   get_user_controller,
   update_user_block_controller,
   update_user_controller
)

from app.schemas.user_schema import UserUpdate


router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


# --------------------------------
# GET MY PROFILE
# --------------------------------
@router.get("/me")
async def get_my_profile(
    current_user: dict = Depends(get_current_user)
):
    return await get_my_profile_controller(
        str(current_user["_id"])
    )


# --------------------------------
# UPDATE MY PROFILE
# --------------------------------
@router.patch("/me")
async def update_my_profile(
    data: UserUpdate,
    current_user: dict = Depends(get_current_user)
):
    return await update_user_controller(
        str(current_user["_id"]),
        data
    )


# --------------------------------
# GET ALL USERS (ADMIN ONLY)
# --------------------------------
@router.get("/")
async def get_users(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    current_user: dict = Depends(get_admin_user)
):
    return await get_all_users_controller(page, limit)


# --------------------------------
# GET USER BY ID (ADMIN ONLY)
# --------------------------------
@router.get("/{user_id}")
async def get_user_by_id(
    user_id: str,
    current_user: dict = Depends(get_admin_user)
):
    return await get_user_controller(user_id)


# --------------------------------
# BLOCK / UNBLOCK USER (ADMIN ONLY)
# --------------------------------
@router.patch("/{user_id}/block")
async def block_user(
    user_id: str,
    is_blocked: bool = Query(...),
    current_user: dict = Depends(get_admin_user)
):
    return await update_user_block_controller
    (
        user_id,
        is_blocked
    )