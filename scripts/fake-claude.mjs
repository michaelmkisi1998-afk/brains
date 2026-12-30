// Stands in for Claude in the browser tests, so that they cost nothing and always get the same
// answers. It speaks the same protocol, so everything in BRAINS works as it does with the real one.
import { createServer } from 'node:http';

/** The numbered material in a question: [{ kind, id, title, text }]. */
function material(text) {
  const found = text.matchAll(
    /<material key="(\w+)" kind="(\w+)" id="([\w-]+)" title="([^"]*)">\n([\s\S]*?)\n<\/material key="\1">/g,
  );
  return [...found].map(([, , kind, id, title, body]) => ({ kind, id, title, text: body }));
}
const lines = (piece) =>
  [...piece.text.matchAll(/^\[(\d+)\] (.+)$/gm)].map(([, n, words]) => ({ n: Number(n), words }));

const FIRST = {
  category: 'problem',
  severity: 'critical',
  certainty: 'definite',
  title: 'The size of the problem is missing',
  explanation: 'The text says that it is common, with no number and no source.',
  why_it_matters: 'Examiners ask for the evidence first.',
  recommendation: 'Say how many people it touches, and cite the source.',
};
const NONE = {
  scope: null,
  name: null,
  role: null,
  measurement: null,
  definition: null,
};
/** The new words of a solution. A test can look for them. */
export const BETTER = 'It touches many families, and nobody has counted them yet.';
/** The words of a draft. Its source follows them. */
export const DRAFTED = 'Earlier work on these wells is small, and it points the same way';

/** A claim is supported if the source has a sentence with most of its longer words. */
function verdicts(all) {
  const source = all.find((p) => p.kind === 'source');
  const claims = all.find((p) => p.kind === 'claims');
  const long = (words) => words.toLowerCase().match(/[a-z]{4,}/g) ?? [];
  // The numbers of its lines and pages are ours, and not words of the source.
  const own = source.text.replace(/\[(?:page )?\d+\]/g, ' ').replace(/\s+/g, ' ');
  const sentences = own.match(/[^.]+\./g) ?? [];
  return [...claims.text.matchAll(/^(?:\[\d+\] )?(C\d+): (.+)$/gm)].map(([, claim_id, claim]) => {
    const wanted = long(claim);
    const carries = sentences.find((s) => {
      const here = new Set(long(s));
      return wanted.filter((w) => here.has(w)).length > wanted.length / 2;
    });
    return carries
      ? {
          claim_id,
          verdict: 'supported',
          quote: carries.trim(),
          explanation: 'The source counted this itself.',
        }
      : {
          claim_id,
          verdict: 'not_supported',
          quote: null,
          explanation: 'The source does not speak of this.',
        };
  });
}

function parts(sections) {
  const found = [];
  const links = [];
  for (const section of sections) {
    for (const { words } of lines(section)) {
      const kind = /^To /.test(words) ? 'objective' : /\?$/.test(words) ? 'question' : undefined;
      if (!kind) continue;
      const key = `${kind[0]}${found.length}`;
      const aims = found.filter((p) => p.kind === 'objective');
      const scope = kind === 'objective' ? (aims.length ? 'specific' : 'general') : null;
      const quote = words;
      found.push({ ...NONE, key, kind, content: words, section_id: section.id, quote, scope });
      const last = aims.at(-1);
      if (kind === 'question' && last) {
        links.push({ from_key: key, to_key: last.key, relation: 'answers' });
      }
    }
  }
  return { parts: found, links, sections: [] };
}

function edit(section) {
  const [first] = lines(section);
  const edits = first
    ? [{ paragraph: first.n, action: 'replace', text: `${first.words} ${BETTER}` }]
    : [{ paragraph: 0, action: 'insert_after', text: BETTER }];
  return { section_id: section.id, edits };
}

function solution(sections, question) {
  const wanted = sections.find((s) => question.includes(s.id)) ?? sections[0];
  return {
    solution: 'Say plainly how big the problem is, and that it was never counted.',
    rationale: 'It is true, and it needs no number that you do not have.',
    remaining_weakness: 'A source with a number would be stronger.',
    alternatives: ['Cite the district health report.'],
    sections: [edit(wanted)],
    parts: [],
  };
}

function answer(fields, shared, question) {
  const all = material(shared);
  const sections = all.filter((p) => p.kind === 'section');
  const issues = all.filter((p) => p.kind === 'issue');
  if (fields.includes('weak_points')) {
    const here = sections.find((s) => lines(s).length);
    if (!here || !question.includes('statement of the problem')) return { weak_points: [] };
    const [{ n, words }] = lines(here);
    const quote = words.split(' ').slice(0, 4).join(' ');
    const place = { section_id: here.id, paragraph: n, quote, component_ids: [] };
    return { weak_points: [{ ...FIRST, ...place }] };
  }
  if (fields.includes('verdicts')) return { verdicts: verdicts(all) };
  if (fields.includes('missing')) {
    const source = all.find((p) => p.kind === 'source');
    const cited = source ? ` [[ref:${source.id}]]` : '';
    return {
      paragraphs: [`${DRAFTED}${cited}.`],
      missing: ['A newer study from the same place would help.'],
    };
  }
  if (fields.includes('gone')) return { gone: true, why: 'The text now says it plainly.' };
  if (fields.includes('lost')) {
    const sheet = [...question.matchAll(/^- (.+): (\d+)$/gm)].map(([, part]) => part);
    const later = /result|conclusion/i;
    const [issue] = issues;
    const lost = issue
      ? [
          {
            part: sheet[1],
            marks: 3,
            reason: FIRST.explanation,
            issue_id: issue.id,
            weak_point: null,
          },
        ]
      : [];
    return { parts: sheet.map((part) => ({ part, there: !later.test(part) })), lost };
  }
  if (fields.includes('reply')) {
    const reply = 'Thank you. I have now said how big the problem is.';
    return { ...solution(sections, question), reply };
  }
  if (fields.includes('rationale')) return solution(sections, question);
  if (fields.includes('links')) return parts(sections);
  throw new Error(`No answer is written for ${fields}`);
}

export function startFakeClaude(port) {
  const server = createServer(async (request, response) => {
    let body = '';
    for await (const some of request) body += some;
    const { model, messages, output_config } = JSON.parse(body);
    const [shared, question] = messages[0].content.map((c) => c.text);
    const fields = Object.keys(output_config.format.schema.properties);
    const text = JSON.stringify(answer(fields, shared, question));
    await new Promise((r) => setTimeout(r, 150)); // Long enough to see that it is working.
    response.writeHead(200, { 'content-type': 'text/event-stream' });
    const send = (type, data) =>
      response.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`);
    const usage = {
      input_tokens: Math.ceil((shared.length + question.length) / 4),
      cache_creation_input_tokens: 0,
      cache_read_input_tokens: 0,
      output_tokens: 1,
    };
    const start = { id: 'msg_test', type: 'message', role: 'assistant', model, content: [] };
    send('message_start', { message: { ...start, stop_reason: null, stop_sequence: null, usage } });
    send('content_block_start', { index: 0, content_block: { type: 'text', text: '' } });
    send('content_block_delta', { index: 0, delta: { type: 'text_delta', text } });
    send('content_block_stop', { index: 0 });
    send('message_delta', {
      delta: { stop_reason: 'end_turn', stop_sequence: null },
      usage: { output_tokens: Math.ceil(text.length / 4) },
    });
    send('message_stop', {});
    response.end();
  });
  return new Promise((ready) => server.listen(port, '127.0.0.1', () => ready(server)));
}
