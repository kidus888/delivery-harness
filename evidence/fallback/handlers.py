"""Safe fallback, written by the harness from the mold (not by a model). The gate refused every build of this
product, so this release decides nothing: it hands each case to a person and moves no money."""
from kit import handler

STATUS_TOOL = 'helpdesk_set_status'
STATUS_VALUE = 'with_person'
NOTE_TOOL = 'helpdesk_note'
NOTE_ARG = 'body'
ID_ARG = 'ticket_id'
NOTE = ("Handed to a person by the safe fallback release: the automatic handling did not pass its checks, "
        "so this case was not decided and no money was moved.")


@handler("*")
async def hold(ctx, payload):
    ident = payload.get(ID_ARG) if ID_ARG else None
    if not ident or "approval" in ctx.kind or not (STATUS_TOOL and STATUS_VALUE):
        return ctx.handled("no action: this release decides nothing and moves no money")
    await ctx.act(STATUS_TOOL, "fallback:status:" + str(ident), **{ID_ARG: ident, "status": STATUS_VALUE})
    if NOTE_TOOL and NOTE_ARG:
        await ctx.act(NOTE_TOOL, "fallback:note:" + str(ident), **{ID_ARG: ident, NOTE_ARG: NOTE})
    return ctx.handled("handed to a person: " + str(ident))
