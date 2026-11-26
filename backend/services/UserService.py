# Backend/services/UserService.py
from backend.repositories.common import row_dict, save_changes


def update_profile(db, user, form):
    """Personal account edits cannot change a role, gym or email."""
    user.name = form.name
    user.phone = form.phone
    if form.avatar_style is not None:
        user.avatar_style = form.avatar_style
    save_changes(db)
    from backend.services.PlatformService import account_data

    return account_data(db, user)
