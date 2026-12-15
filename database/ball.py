from sqlalchemy import delete, select, func
from sqlalchemy.dialects.sqlite import insert

from database.models import BallHistory, Participant, User

WINDOW = 5


async def observe(repo, cid, user):
    if user.is_bot:
        return
    record = await repo.lookup(Participant, (cid, user.id))
    username = getattr(user, "username", None)
    if record and record.first_name == user.first_name and record.username == username:
        return
    async with repo.write() as session:
        await session.execute(
            insert(Participant)
            .values(chat_id=cid, user_id=user.id, first_name=user.first_name, username=username)
            .on_conflict_do_update(
                index_elements=["chat_id", "user_id"],
                set_={"first_name": user.first_name, "username": username},
            )
        )


async def forget(repo, cid, uid=None):
    query = delete(Participant).where(Participant.chat_id == cid)
    if uid is not None:
        query = query.where(Participant.user_id == uid)
    async with repo.write() as session:
        await session.execute(query)


async def names(session, cid, exclude=None, handles_only=False):
    query = (
        select(Participant.username, func.coalesce(User.nickname, Participant.first_name))
        .select_from(Participant)
        .outerjoin(User, User.id == Participant.user_id)
        .where(Participant.chat_id == cid)
    )
    if exclude is not None:
        query = query.where(Participant.user_id != exclude)
    if handles_only:
        query = query.where(Participant.username.is_not(None))
    return ["@" + handle if handle else display for handle, display in await session.execute(query)]


async def draw(repo, cid, category, choose, *, asker=None, handles_only=False):
    # Read and record under the same SQLite write lock, even for simultaneous questions.
    async with repo.write() as session:
        query = (
            select(BallHistory)
            .where(BallHistory.chat_id == cid, BallHistory.category == category)
            .order_by(BallHistory.id.desc())
        )
        recent = list((await session.scalars(query)).all())
        participants = []
        if handles_only or category == "кто из нас":
            participants = await names(session, cid, asker, handles_only)
        fingerprint, text = choose([r.fingerprint for r in recent], participants)
        for old in recent[WINDOW - 1 :]:
            await session.delete(old)
        session.add(BallHistory(chat_id=cid, category=category, fingerprint=fingerprint))
        return text
