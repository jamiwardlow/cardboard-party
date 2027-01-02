"""
Transactional email bodies (#63). Pure: event dict in, {subject, html, text} out.
Markup is the #45 prototype's variant A (Gig Poster): inline styles and tables only,
since mail clients ignore most CSS. Every piece of user data goes through escape().
"""
import datetime
from html import escape

from discord_notify import fmt_time

FROM = 'Cardboard Party <noreply@mail.cardboardparty.gg>'
SUPPORT = 'support@cardboardparty.gg'

_FONTS = ('<link href="https://fonts.googleapis.com/css2?family=Grenze+Gotisch:wght@800'
          '&family=Space+Grotesk:wght@700&family=Archivo:wght@400;600&display=swap" rel="stylesheet">')
_DISP = "'Grenze Gotisch', Georgia, serif"
_LAB = "'Space Grotesk', Arial, sans-serif"
_BODY = 'Archivo, Arial, sans-serif'
_RING = 'border:2px solid #000;box-shadow:inset 0 0 0 3px #8A72AD;outline:3px solid #000;'


def _day(iso: str) -> str:
    """'2026-12-27' -> 'Sun 27 Dec'; anything unparseable comes back unchanged."""
    try:
        return datetime.date.fromisoformat((iso or '')[:10]).strftime('%a %-d %b')
    except ValueError:
        return iso or ''


def registration_confirmation(event: dict, event_url: str) -> dict:
    when = ' · '.join(x for x in (_day(event.get('date')), fmt_time(event.get('start_time'))) if x)
    fmt = event.get('format') or ''
    cap = event.get('registration_cap')
    n = len(event.get('players') or [])
    count = f'{n} of {cap} players' if cap else f'{n} players'
    details = [(k, v) for k, v in (('When', when), ('Where', event.get('location') or ''),
                                   ('Format', fmt), ('Players', count)) if v]
    name = event.get('name') or 'your event'
    drop_by = _day(event.get('unenroll_end'))
    drop_url = f'{event_url}#drop'
    # Emblem PNG on the same host as the link: SVG/relative URLs don't render in Gmail/Outlook.
    emblem = event_url.split('/events/')[0] + '/static/apple-touch-icon.png'

    subject = f'You’re in: {name}'
    pre = '. '.join(x for x in (' at '.join(x for x in (when, event.get('location')) if x),
                                'Here’s everything you need.') if x)

    e = escape
    rows = ''.join(
        f'<tr><td style="font:700 11px {_LAB};text-transform:uppercase;letter-spacing:.06em;'
        f'color:#B8B2C6;padding:6px 14px 6px 0;vertical-align:top;width:72px">{k}</td>'
        f'<td style="padding:5px 0">{e(v)}</td></tr>' for k, v in details)
    drop_html = (f'Can’t make it? <a href="{e(drop_url)}" style="color:#A1CA76">Drop by {e(drop_by)}</a>'
                 if drop_by else
                 f'Can’t make it? <a href="{e(drop_url)}" style="color:#A1CA76">Drop out</a>')
    html = f'''<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="dark">{_FONTS}
<style>body{{margin:0}}a{{color:inherit}}@media (max-width:480px){{.px{{padding-left:18px!important;padding-right:18px!important}}}}</style>
</head><body><div style="display:none;max-height:0;overflow:hidden">{e(pre)}</div>
<div style="background:#0D0B10;padding:0 0 28px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:28px 0 8px">
<img src="{e(emblem)}" width="64" height="64" alt="" style="display:block;border:0">
<div style="font:800 26px {_DISP};color:#F4F9E4;margin-top:6px">Cardboard Party</div></td></tr></table>
<table role="presentation" align="center" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:12px auto 0">
<tr><td class="px" style="background:#17141C;{_RING}padding:26px 28px">
<div style="font:700 12px {_LAB};letter-spacing:.08em;text-transform:uppercase;color:#A1CA76;margin-bottom:6px">You’re in</div>
<div style="font:800 34px/1.1 {_DISP};color:#F4F9E4;margin-bottom:18px">{e(name)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font:15px/1.5 {_BODY};color:#F4F9E4">{rows}</table>
<div style="margin:22px 0 8px"><a href="{e(event_url)}" style="display:inline-block;background:#F2E52E;color:#0D0B10;font:700 14px {_LAB};text-transform:uppercase;letter-spacing:.04em;padding:13px 22px;text-decoration:none;border:2px solid #000">Open the event page</a></div>
<p style="font:14px/1.6 {_BODY};color:#B8B2C6;margin:18px 0 0">Pairings, standings and your decklist all live there.
{drop_html} so someone on the waitlist gets your seat.</p></td></tr>
<tr><td class="px" style="padding:20px 28px 0;font:12px/1.6 {_BODY};color:#B8B2C6;text-align:center">You got this because you registered for this event. It’s a one-off receipt, not a mailing list.<br>Cardboard Party · cardboardparty.gg</td></tr>
</table></div></body></html>'''

    text = (f"You're registered for {name}.\n\n"
            + ''.join(f'{k + ":":<9}{v}\n' for k, v in details)
            + f'\nEvent page (pairings, standings, your decklist):\n{event_url}\n\n'
            + (f"Can't make it? Drop by {drop_by} so someone on the waitlist gets your seat:\n"
               if drop_by else "Can't make it? Drop out so someone on the waitlist gets your seat:\n")
            + f'{drop_url}\n\n--\nCardboard Party · cardboardparty.gg\n'
            "You got this because you registered for this event. It's a one-off receipt, not a mailing list.")
    return {'subject': subject, 'html': html, 'text': text}


def report_notice(report: dict, admin_url: str) -> dict:
    """Plain notice to the support address for a new report (#53)."""
    rows = [('Target', f"{report['target_type']}: {report.get('target_label') or ''} ({report['target_id']})"),
            ('Reason', report['reason']), ('Note', report.get('note') or '—'),
            ('Reporter', report['reporter_id'])]
    text = ''.join(f'{k}: {v}\n' for k, v in rows) + f'\nReview it: {admin_url}\n'
    html = ('<table>' + ''.join(f'<tr><td><b>{k}</b></td><td>{escape(v)}</td></tr>' for k, v in rows)
            + f'</table><p><a href="{escape(admin_url)}">Open the reports queue</a></p>')
    return {'subject': f"New report: {report['target_type']} ({report['reason']})",
            'html': html, 'text': text}


def announcement(event: dict, message: str, event_url: str, unsubscribe_url: str) -> dict:
    """An organizer's announcement to players (#64). Carries the one-click unsubscribe
    headers (RFC 8058) plus a visible link, both to the signed /unsubscribe/<token> URL."""
    name = event.get('name') or 'your event'
    e = escape
    paras = ''.join(f'<p style="margin:0 0 12px">{e(line)}</p>'
                    for line in message.split('\n') if line.strip())
    html = f'''<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="dark">{_FONTS}<style>body{{margin:0}}</style></head>
<body><div style="display:none;max-height:0;overflow:hidden">{e(message[:120])}</div>
<div style="background:#0D0B10;padding:28px 0">
<table role="presentation" align="center" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto">
<tr><td style="background:#17141C;{_RING}padding:26px 28px">
<div style="font:700 12px {_LAB};letter-spacing:.08em;text-transform:uppercase;color:#A1CA76;margin-bottom:6px">Announcement</div>
<div style="font:800 30px/1.1 {_DISP};color:#F4F9E4;margin-bottom:18px">{e(name)}</div>
<div style="font:15px/1.6 {_BODY};color:#F4F9E4">{paras}</div>
<div style="margin:18px 0 0"><a href="{e(event_url)}" style="display:inline-block;background:#F2E52E;color:#0D0B10;font:700 14px {_LAB};text-transform:uppercase;letter-spacing:.04em;padding:13px 22px;text-decoration:none;border:2px solid #000">Open the event page</a></div>
</td></tr>
<tr><td style="padding:20px 28px 0;font:12px/1.6 {_BODY};color:#B8B2C6;text-align:center">You got this because you’re registered for {e(name)} and turned on announcement email.<br>
<a href="{e(unsubscribe_url)}" style="color:#B8B2C6">Unsubscribe from announcement email</a> · Cardboard Party · cardboardparty.gg</td></tr>
</table></div></body></html>'''
    text = (f'Announcement: {name}\n\n{message}\n\nEvent page: {event_url}\n\n--\n'
            "You got this because you're registered for this event and turned on announcement email.\n"
            f'Unsubscribe: {unsubscribe_url}\n')
    return {'subject': f'{name}: announcement', 'html': html, 'text': text,
            'headers': {'List-Unsubscribe': f'<{unsubscribe_url}>',
                        'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click'}}
