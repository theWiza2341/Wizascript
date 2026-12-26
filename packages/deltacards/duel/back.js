// packages/deltacards/duel/back.js (1.10.0)
//
// "Your match is still running": on any page while a Deltacards match of yours goes on without you (its tab was closed, or
// you went elsewhere), a toast with a way back. The other player keeps playing, and only your turn timer runs meanwhile.
import { isBossPage, isWatchPage } from '../../core/boss-page.js';
import { server } from '../../core/account.js';
import { toastClick } from '../../core/toast.js';
import { dropMatch, duelUrl, runningMatch } from './net.js';

export async function offerReturn(plugin) {
  const m = runningMatch(); if (!m || isBossPage() || isWatchPage()) return;
  try {
    const r = await (await fetch(`${(await server()).replace(/\/+$/, '')}/v1/duel/match/${m.room}`)).json();
    if (!r.live) { dropMatch(m.room); return; }
    if (r.here && r.here[m.seat]) return;   // it's open in another tab
    const vs = String(m.vs || 'your opponent').replace(/[<>&"]/g, '');
    plugin.toast({ title: 'Deltacards match', text: `Your match against ${vs} is still running.`, className: 'dismissable', buttons: [{ text: 'Return to match', className: 'dismiss', ...toastClick(() => { location.href = duelUrl(m.room); }) }] });
  } catch (e) { /* the server can't be reached: nothing to offer */ }
}
