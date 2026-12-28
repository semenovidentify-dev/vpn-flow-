"""Prepare one explicit owner-approved Telegram action without posting any fallback."""
import secrets
from telethon import functions, types, utils


async def prepare(client, peer, caption, files, valid):
    api=functions.messages
    ids=[]
    while len(ids)<max(1,len(files)):
        number=secrets.randbits(63)
        if number and number not in ids:
            ids.append(number)
    if not files:
        return api.SendMessageRequest(peer=peer,message=caption,random_id=ids[0],no_webpage=True),ids
    # Telegram groups photos together or documents together. A mixed set is all documents.
    docs=any(pdf for _,pdf in files)
    group=[]
    for i,(data,pdf) in enumerate(files):
        if not valid():
            raise ValueError()
        name='portfolio-'+str(i+1)+('.pdf' if pdf else '.jpg')
        handle=await client.upload_file(data,file_name=name)
        if not valid():
            raise ValueError()
        if docs:
            media=types.InputMediaUploadedDocument(handle,'application/pdf' if pdf else 'image/jpeg',
                    [types.DocumentAttributeFilename(name)],force_file=True)
        else:
            media=types.InputMediaUploadedPhoto(handle)
        if len(files)==1:
            return api.SendMediaRequest(peer=peer,message=caption,media=media,random_id=ids[0]),ids
        # UploadMedia is not a sent message. Resolve temporary handles before sending one album.
        uploaded=await client(api.UploadMediaRequest(peer=peer,media=media))
        media=(types.InputMediaDocument(utils.get_input_document(uploaded.document)) if docs
               else types.InputMediaPhoto(utils.get_input_photo(uploaded.photo)))
        group.append(types.InputSingleMedia(media,caption if i==0 else '',random_id=ids[i]))
    return api.SendMultiMediaRequest(peer=peer,multi_media=group),ids


def confirmed(result,ids):
    if len(ids)==1 and isinstance(result,types.UpdateShortSentMessage):
        return result.id
    acks={u.random_id:u.id for u in getattr(result,'updates',[]) if isinstance(u,types.UpdateMessageID)}
    if not all(type(acks.get(i)) is int and acks[i]>0 for i in ids):
        return 0
    return acks[ids[0]] if len({acks[i] for i in ids})==len(ids) else 0

