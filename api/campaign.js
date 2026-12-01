/* =============================================================================
   /api/campaign/ — the holiday promotion email, from the dashboard
   (api/_lib/campaign.js does the work).

   GET                                   where it stands: who gets it, who is left
                                         off and why, the test, delivery so far
   POST {action: 'test'}                 send the test to the office
   POST {action: 'send', expect: N}      send the next batch; N is the number
                                         still to go that the dashboard showed

   Session-gated. No CSRF token: the session cookie is SameSite=Strict, so it
   never rides a request that started on another site.
   ============================================================================= */
'use strict';

const { serve, json } = require('./_lib/web.js');
const { requireSession } = require('./_lib/auth.js');
const { status, sendTest, sendBatch } = require('./_lib/campaign.js');

async function GET({ request, env }) {
  const denied = await requireSession(request, env);
  if (denied) return denied;
  if (!env.DB) return json({ error: 'No database is connected (DATABASE_URL).' }, 503);
  return json(await status(env));
}

async function POST({ request, env }) {
  const denied = await requireSession(request, env);
  if (denied) return denied;
  if (!env.DB) return json({ error: 'No database is connected (DATABASE_URL).' }, 503);
  let body = {};
  try { body = await request.json(); } catch { return json({ error: 'Bad JSON.' }, 400); }
  if (body.action === 'test') return json(await sendTest(env));
  if (body.action === 'send') return json(await sendBatch(env, { expect: body.expect }));
  return json({ error: 'Unknown action.' }, 400);
}

module.exports = serve({ GET, POST });
