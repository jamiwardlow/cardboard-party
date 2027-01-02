// Pure helpers over GET /api/events/<id>, mirroring static/js/event.js so app and web agree.

export type Match = {
  player1_id: string; player2_id: string; winner_id?: string | null; result?: string | null;
  is_bye?: boolean; stage?: string; table?: number | null;
};
export type Player = { id: string; name: string; google_id?: string | null; dropped?: boolean; discord?: string | null;
  has_decklist?: boolean; decklist_status?: 'valid' | 'warnings' | 'errors' | 'none' | null;
};
export type Standing = {
  id: string; name: string; points: number; omw: number; gw: number; dropped?: boolean;
  wins?: number; losses?: number; draws?: number;
};
export type EventDetail = {
  id: string; name: string; players: Player[]; rounds: Match[][];
  standings?: Standing[]; round_standings?: Standing[][];
  standings_hidden?: boolean; pairings_hidden?: boolean;
  status?: string; num_rounds?: number | null; structure?: string;
  cut_size?: number | null; planned_cut_size?: number | null; cut_seeds?: Record<string, number>;
  tables_enabled?: boolean; table_labels?: Record<string, string>;
  my_waitlist?: { status: string; position: number; total: number } | null; waitlist_count?: number;
  owner_name?: string; date?: string; start_time?: string; location?: string; format?: string; game?: string;
  event_type?: string; registration_cap?: number | null; entry_cost?: string; description?: string;
  is_full?: boolean; entry_code_required?: boolean; best_of?: number; advanced?: boolean; can_manage?: boolean;
  intentional_draws_frowned?: boolean; requires_decklists?: boolean;
};

export type Stage = 'notstarted' | 'inprogress' | 'completed';
export type Section = 'info' | 'players' | 'waitlist' | 'rounds' | 'standings' | 'bracket';

export const isBracketRound = (r: Match[] | undefined) => !!r?.length && r[0].stage === 'bracket';
export const bracketRoundName = (n: number) =>
  n === 1 ? 'Finals' : n === 2 ? 'Semifinals' : n === 4 ? 'Quarterfinals' : `Top ${n * 2}`;
export const isDrawResult = (r?: string | null) => r === 'draw' || r === '0-0-3';
export const isDone = (m: Match) => !!m.is_bye || !!m.winner_id || isDrawResult(m.result);

export function roundLabel(e: EventDetail, i: number) {
  const r = e.rounds[i];
  return isBracketRound(r) ? bracketRoundName(r.length) : `Round ${i + 1}`;
}

export function eventStage(e: EventDetail): Stage {
  const rounds = e.rounds ?? [];
  if (!rounds.length) return 'notstarted';
  if (e.status === 'finished') return 'completed';
  const last = rounds[rounds.length - 1];
  if (isBracketRound(last)) return last.length === 1 && last[0].winner_id ? 'completed' : 'inprogress';
  const swiss = rounds.filter((r) => !isBracketRound(r));
  const planned = e.num_rounds || Math.ceil(Math.log2(Math.max(e.players.length, 2)));
  return swiss.length >= planned && swiss[swiss.length - 1].every(isDone) ? 'completed' : 'inprogress';
}

// Matches web's "reorder by stage": what matters now goes first.
export const SECTION_ORDER: Record<Stage, Section[]> = {
  notstarted: ['info', 'players', 'waitlist'],
  inprogress: ['rounds', 'standings', 'bracket', 'players', 'info'],
  completed: ['standings', 'bracket', 'rounds', 'players', 'info'],
};

export const myPlayer = (e: EventDetail, uid?: string | null) =>
  uid ? e.players.find((p) => p.google_id === uid && !p.dropped) : undefined;

// The viewer's unreported match in the latest round, pinned on top.
export function myMatch(e: EventDetail, uid?: string | null): Match | undefined {
  const me = myPlayer(e, uid);
  const last = e.rounds[e.rounds.length - 1];
  if (!me || !last) return undefined;
  return last.find((m) => !m.is_bye && !isDone(m) && (m.player1_id === me.id || m.player2_id === me.id));
}

// Games won by `id` in m, from 'a-b-d': winner shows max(a,b), loser min(a,b).
export function seatGames(m: Match, id: string): number | null {
  const parts = (m.result ?? '').split('-').map(Number);
  if (parts.length < 2 || parts.some(isNaN) || !m.winner_id) return null;
  const [a, b] = parts;
  return m.winner_id === id ? Math.max(a, b) : Math.min(a, b);
}

export function tableHeading(e: EventDetail, m: Match) {
  if (m.is_bye) return 'Bye';
  if (m.table != null) {
    const label = e.table_labels?.[String(m.table)];
    return `Table ${m.table}${label ? ` · ${label}` : ''}`;
  }
  return e.tables_enabled ? 'Table TBD' : 'Match';
}

export const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

// My Events: in-progress events first, otherwise the server's order.
export const pinInProgress = <T extends EventDetail>(list: T[]) =>
  list.map((e) => ({ e, live: eventStage(e) === 'inprogress' }))
    .sort((a, b) => Number(b.live) - Number(a.live));

// Result choices for m, mirroring web's result modal. `result` is from player1's side.
export type ResultOption = { key: string; label: string; winner_id: string | null; result: string };
export function resultOptions(e: EventDetail, m: Match): ResultOption[] {
  const name = (id: string) => e.players.find((p) => p.id === id)?.name ?? id;
  const scores = e.best_of === 1 ? ['1-0'] : ['2-0', '2-1', '1-0-1'];
  const opts: ResultOption[] = [m.player1_id, m.player2_id].flatMap((w) => scores.map((sc) => {
    const [a, b, d] = sc.split('-');
    const result = w === m.player1_id ? sc : [b, a, d].filter(Boolean).join('-');
    return { key: `${w}:${sc}`, label: `${name(w)} wins ${sc.replace(/-/g, '–')}`, winner_id: w, result };
  }));
  opts.push({ key: 'draw', label: 'Draw 1–1', winner_id: null, result: 'draw' });
  if (e.advanced && !e.intentional_draws_frowned && e.best_of !== 1) {
    opts.push({ key: 'id', label: 'Intentional draw 0–0–3', winner_id: null, result: '0-0-3' });
  }
  return opts;
}
