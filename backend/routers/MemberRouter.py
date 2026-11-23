from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from Backend.database import get_db
from Backend.dependencies import gym_user, accessible_member
from Backend.models import User
from Backend.services import MemberService as service

router = APIRouter(prefix="/members", tags=["Members"])
@router.get("/{member_id}")
def read(member_id: int, user: User = Depends(gym_user), db: Session = Depends(get_db)):
 account, profile = accessible_member(db, user, member_id)
 return service.member_data(db, account)