#!/usr/bin/env node
'use strict';
// Catalog adapter for the existing transcript-to-brief/design workflow, not a new agent.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ROOT = path.resolve(__dirname, '..');
const normalize = text => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const words = text => normalize(text).match(/[a-z0-9]+/g) || [];
const money = text => [...text.matchAll(/\$\s*(\d+(?:[.,]\d{1,2})?)/g)].map(m => ({ text: m[0], value: Number(m[1].replace(',', '.')) }));
const splitItems = text => text.split(/[;.!?]+/).map(s => s.trim()).filter(Boolean);
const hash = content => crypto.createHash('sha256').update(content).digest('hex');

function validateValue(value, schema) {
  if (schema.type === 'array') {
    if (!Array.isArray(value) || value.length !== schema.minItems || value.length !== schema.maxItems) throw Error('Invalid parameter cardinality');
    value.forEach((v, i) => validateValue(v, schema.prefixItems?.[i] || schema.items));
  } else if (schema.type === 'integer') {
    if (!Number.isInteger(value) || value < schema.minimum || value > schema.maximum) throw Error('Invalid odometer row');
  } else if (schema.type !== 'string' || typeof value !== 'string') throw Error('Invalid parameter type');
}

function validateParameters(board, parameters) {
  if (!parameters || typeof parameters !== 'object' || Array.isArray(parameters)) throw Error('Parameters must be an object');
  for (const [key, value] of Object.entries(parameters)) {
    const definition = board.parameters.find(p => p.id === key);
    if (!definition || !definition.bindings.length) throw Error(`Unverified parameter: ${board.id}.${key}`);
    validateValue(value, definition.schema);
  }
}

function parseTranscript(input) {
  if (!['final-cut', 'synthetic-demo'].includes(input.clock)) throw Error('Use clock final-cut or synthetic-demo, never source-take timing.');
  let segments = input.segments;
  if (!segments && Array.isArray(input.words)) {
    segments = [];
    let group = [];
    for (const word of input.words) {
      if (!Number.isFinite(word.start) || !Number.isFinite(word.end) || word.end <= word.start || typeof (word.word ?? word.text) !== 'string') throw Error('Invalid timed word');
      group.push(word);
      if (/[.!?]$/.test(word.word ?? word.text)) { segments.push(group); group = []; }
    }
    if (group.length) segments.push(group);
    segments = segments.map((group, i) => ({ id: `words-${i + 1}`, start: group[0].start, end: group.at(-1).end, text: group.map(w => w.word ?? w.text).join(' ') }));
  }
  if (!segments && typeof input.text === 'string' && input.text.trim()) return [{ id: 'untimed-1', text: input.text }];
  if (!Array.isArray(segments) || !segments.length) throw Error('A transcript with segments, words or text is required.');
  let previous = 0;
  const ids = new Set();
  return segments.map((s, i) => {
    const id = s.id || `segment-${i + 1}`;
    if (ids.has(id) || typeof s.text !== 'string' || !s.text.trim()) throw Error('Invalid or duplicate transcript segment');
    ids.add(id);
    if (!Number.isFinite(s.start) || !Number.isFinite(s.end) || s.start < previous || s.end <= s.start) throw Error('Overlapping or invalid final-cut segment timing');
    previous = s.end;
    return { ...s, id };
  });
}

// These are content mappings onto inspected DOM bindings. No data geometry is invented.
function propose(board, segment) {
  const text = segment.text, n = normalize(text), amounts = money(text);
  const note = 'Ejemplo ilustrativo de la transcripción.';
  const result = (intent, strength, parameters, takeaway, data = null) => ({ intent, strength, parameters, takeaway, data });
  const defaults = id => structuredClone(board.parameters.find(p => p.id === id)?.default);
  switch (board.id) {
    case 'D53Steps': {
      const items = text.split(/(?:primero|segundo|tercero|cuarto)\s*[:,.]?\s*/i).slice(1).map(s => s.trim().replace(/[.;]+$/, ''));
      if (items.length === 4) return result('process', 14, { heading: 'Organiza tu dinero', stepLabels: items, stepNumbers: ['01', '02', '03', '04'] }, 'Convertir cuatro acciones en una secuencia legible.');
      break;
    }
    case 'H145Recap': {
      const match = text.match(/(?:en resumen|recuerda|para terminar)\s*[:,]\s*([\s\S]+)/i);
      const items = match && splitItems(match[1]);
      if (items?.length === 3) return result('recap', 14, { heading: 'Tres ideas para recordar', itemNumbers: ['01', '02', '03'], itemTexts: items, note: 'Resumen de las tres acciones de la narración.' }, 'Cerrar con tres acciones que el espectador pueda recordar.');
      break;
    }
    case 'H144MythFact': {
      const m = text.match(/mito\s*:\s*([\s\S]+?)\s*realidad\s*:\s*([\s\S]+)/i);
      if (m) return result('myth-fact', 14, { heading: 'Revisa esta creencia', mythLabel: 'MITO', myth: m[1].trim(), factLabel: 'REALIDAD', fact: m[2].trim(), note: 'Contraste expresado en la narración.' }, 'Separar una creencia de su explicación.');
      break;
    }
    case 'C244Receipt': {
      if (!/total/i.test(text)) break;
      const total = text.match(/total\s*:?\s*\$\s*(\d+(?:[.,]\d{1,2})?)/i);
      const rowsText = text.split(/\btotal\b/i)[0].replace(/[:\s]+$/, '');
      const rows = [...rowsText.matchAll(/(?:^|[,;:]|\bejemplo\s*:)\s*([^,$;:]+?)\s*\$\s*(\d+(?:[.,]\d{1,2})?)/gi)];
      if (!total || rows.length !== 4) break;
      const cents = rows.map(r => Math.round(Number(r[2].replace(',', '.')) * 100));
      if (cents.reduce((a, b) => a + b, 0) !== Math.round(Number(total[1].replace(',', '.')) * 100)) break;
      return result('receipt', 16, { heading: 'Haz visible tu gasto', receiptTitle: 'REGISTRO ILUSTRATIVO', itemLabels: rows.map(r => r[1].trim()), itemAmounts: rows.map(r => '$' + r[2]), totalCaption: 'Total', totalLabel: '$' + total[1], stamp: 'REGISTRADO', note }, 'Mostrar cómo cuatro gastos forman un total.', { labels: rows.map(r => r[1].trim()), valuesCents: cents, totalCents: cents.reduce((a, b) => a + b, 0), illustrative: true });
    }
    case 'C249VersusCards': {
      const a = text.match(/sin presupuesto\s*[,：:]?\s*([^.!?]+)/i), b = text.match(/con presupuesto\s*[,：:]?\s*([^.!?]+)/i);
      if (a && b && money(a[1]).length === 1 && money(b[1]).length === 1) return result('comparison', 14, { heading: 'Dos formas de comprar', cardTitles: ['Sin presupuesto', 'Con presupuesto'], cardAmounts: [money(a[1])[0].text, money(b[1])[0].text], cardCaptions: ['Ejemplo sin planificación', 'Ejemplo con planificación'], connectorLabel: 'o', badge: 'Con presupuesto', note }, 'Comparar los importes de los dos casos narrados.');
      break;
    }
    case 'P228CrossOut': {
      const m = text.match(/en vez de\s+(.+?)[,;]\s*(?:mejor\s+)?(.+?)[.!]?$/i);
      if (m && m[1].length < 22 && m[2].length < 22) return result('replacement', 12, { heading: 'Cambia el hábito', oldPhrase: m[1], newPhrase: m[2], note: 'Cambio de enfoque propuesto en la narración.' }, 'Contrastar el hábito anterior con su reemplazo.');
      break;
    }
    case 'P198Odometer': {
      if (amounts.length !== 1 || amounts[0].value >= 10 || !/diari|al dia|cada dia/.test(n)) break;
      const digits = amounts[0].value.toFixed(2).replace('.', '').split('').map(Number);
      return result('small-recurring-cost', 11, { heading: 'Un gasto pequeño también cuenta', context: 'Importe diario ilustrativo', currencySymbol: '$', decimalSeparator: ',', digitRows: digits.map(d => 10 + d), conclusion: 'Haz visible el gasto diario.', note }, 'Hacer visible el importe diario que menciona el ejemplo.');
    }
    case 'P196Kinetic': {
      const m = text.match(/(?:ahorra|separa|empieza con)\s*(\$\s*\d+(?:[.,]\d{1,2})?)\s*(cada semana|al mes|cada mes)/i);
      if (m) return result('numeric-emphasis', 10, { phrases: ['Tu ahorro', 'empieza con', m[1], m[2]] }, 'Destacar el importe y la frecuencia narrados.');
      break;
    }
    case 'P197MaskReveal': {
      const items = text.split(/[,;]+/).map(s => s.trim().replace(/[.!]+$/, ''));
      if (items.length === 3 && items.every(s => s.length <= 13) && /ahorr|peso|dinero/.test(n)) return result('concept-reveal', 9, { heading: 'Una idea para recordar', phrases: items, note: 'Concepto extraído de la narración.' }, 'Revelar una idea en tres fragmentos.');
      break;
    }
    case 'P237Highlighter': {
      const items = splitItems(text);
      if (items.length === 4 && items.every(s => s.length <= 16) && /ahorr|prioridad/.test(n)) return result('highlight', 9, { heading: 'Ponle orden a tu dinero', phrases: items, note: 'Las frases destacadas proceden de la narración.' }, 'Destacar dos frases dentro de un contraste de cuatro líneas.');
      break;
    }
    case 'C245NodeGraph': {
      const terms = ['ingreso', 'gastos', 'ahorro', 'balance', 'meta'];
      if (terms.every(t => n.includes(t)) && /flujo|recorrido|destino/.test(n)) return result('flow', 11, { heading: 'El recorrido de tu dinero', nodeLabels: ['Ingreso', 'Gastos', 'Ahorro', 'Balance', 'Meta'], note: 'Esquema conceptual descrito en la narración.' }, 'Relacionar cinco conceptos mediante el grafo disponible.');
      break;
    }
    case 'C241ChartFocus': {
      if (['enero', 'febrero', 'marzo', 'abril', 'mayo'].every(t => n.includes(t)) && /ahorr\w*\s+\$\s*100\s+al mes/.test(n) && /total\s*\$\s*500\b/.test(n) && /sin intereses/.test(n)) return result('fixed-bar-chart', 13, { heading: 'El ahorro se construye', periodLabels: defaults('periodLabels'), heroLabel: '$500', heroCaption: 'ahorrados en mayo', note: 'Ejemplo: $100 al mes de enero a mayo, sin intereses.' }, 'Mostrar la serie ilustrativa compatible con las cinco barras fijas.', { values: [100, 200, 300, 400, 500], source: 'explicit-monthly-saving-example', illustrative: true });
      break;
    }
    case 'D45Numbers': {
      if (/68\s*%/.test(text) && /\b3\s+metas/.test(n) && /\$\s*400\b/.test(text) && /gastos/.test(n) && /reserva/.test(n)) return result('fixed-counters', 11, { heading: 'Tu dinero en cifras', shareCaption: 'del ingreso en gastos', goalsCaption: 'metas de ahorro', fundCaption: 'en el fondo de reserva', note }, 'Mostrar las cifras explícitas que coinciden con los contadores fijos.', { fixedValues: [68, 3, 400], illustrative: true });
      break;
    }
    case 'C108Waterfall': {
      if (/precio|compra/.test(n) && amounts.length === 5 && amounts.map(a => a.value).every((v, i) => v === [10, 4, 3, 1.5, 9.5][i]) && /envio/.test(n) && /descuento|cupon/.test(n)) return result('fixed-waterfall', 12, { heading: 'Del precio al total', totalLabel: '$9,50', totalCaption: 'Total ilustrativo', categoryLabels: defaults('categoryLabels'), valueLabels: defaults('valueLabels'), note }, 'Explicar la suma y las rebajas compatibles con la geometría fija.', { values: [10, 4, -3, -1.5, 9.5], illustrative: true });
      break;
    }
    case 'D44Line': {
      const expected = [7.14, 14.29, 21.43, 35.71, 57.14, 78.57, 92.86];
      if (typeof segment.visualData?.source === 'string' && segment.visualData.source.trim() && segment.visualData.progressPercent?.length === 7 && expected.every((v, i) => Number.isFinite(segment.visualData.progressPercent[i]) && Math.abs(segment.visualData.progressPercent[i] - v) < .01) && /meta|ahorro/.test(n)) return result('fixed-line-chart', 11, { heading: 'Avanza hacia tu meta', context: 'Avance ilustrativo del ahorro', callout: 'Progreso hacia la meta', note }, 'Representar exclusivamente la serie aportada que coincide con el SVG fijo.', { ...segment.visualData, illustrative: true });
      break;
    }
  }
  return null;
}

function compatible(catalog, board, style, layout = board.defaultLayout) {
  const contract = catalog.styleContracts[board.styleContract];
  return contract && style.contracts.includes(board.styleContract) && board.compatibleLayouts.includes(layout) && style.compatibleLayouts.includes(layout) && contract.requiredTokens.every(t => typeof style.tokens[t] === 'string');
}

// Reviewed JSON supplies decisions; the existing transcript remains the narration source.
function applyReviewedSelections(plan, input, context) {
  const { catalog, eligible, segments, style, relative, catalogPath } = context;
  if (input.reviewed !== true || !Array.isArray(input.selections) || !input.selections.length) throw Error('Explicit selections must be reviewed and non-empty');
  if (!Number.isFinite(plan.duration) || !segments.every(s => Number.isFinite(s.start))) throw Error('Reviewed selections require timed transcript segments');
  if (input.styleId !== plan.styleId) throw Error('Reviewed selection style does not match the plan');
  let previous = 0;
  const references = (start, end) => segments.filter(s => s.start < end && s.end > start).map(s => ({ id: s.id, start: s.start, end: s.end, text: s.text }));
  const presenter = (start, end) => { if (end > start) plan.passages.push({ mode: 'presenter', start, end, camera: 'fullscreen', sourceSegments: references(start, end), reason: 'Interval not occupied by a reviewed board; retain original presenter and audio.' }); };
  for (const selection of input.selections) {
    const board = eligible.find(b => b.id === selection.boardId);
    if (!board) throw Error('Unknown or incompatible reviewed board ID: ' + selection.boardId);
    const { start, end, layout } = selection;
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < previous || start < 0 || end <= start || end > plan.duration) throw Error('Invalid, overlapping or out-of-bounds reviewed interval');
    if (!Number.isFinite(board.duration) || end - start + 1e-9 < board.duration) throw Error('Reviewed interval is shorter than native board duration');
    if (!compatible(catalog, board, style, layout) || typeof layout !== 'string') throw Error('Incompatible reviewed layout');
    if (selection.styleId && selection.styleId !== style.id) throw Error('Per-board style override is not allowed in this reviewed plan');
    validateParameters(board, selection.parameters);
    const parameters = Object.fromEntries(board.parameters.map(p => [p.id, structuredClone(p.default)]));
    Object.assign(parameters, structuredClone(selection.parameters));
    validateParameters(board, parameters);
    const sourceSegments = references(start, end);
    if (!sourceSegments.length) throw Error('Reviewed board has no overlapping narration source');
    presenter(previous, start);
    plan.scenes.push({ boardId: board.id, start, end, file: relative(path.resolve(path.dirname(catalogPath), board.path)), styleId: style.id, layout, parameters, sourceSegmentIds: sourceSegments.map(s => s.id), sourceSegments, narration: sourceSegments.map(s => s.text).join('\n'), narrationPolicy: 'Full cue references, not a new or trimmed audio script.', takeaway: selection.takeaway || board.educationalPurpose, rationale: { intent: 'reviewed-editorial-selection', nativeDuration: board.duration, durationPolicy: 'Preserve approved in/out and original motion; no time scaling.' }, evidence: { status: 'EDITORIAL_SELECTION_REVIEWED', numericalClaimsVerified: false }, camera: { visible: false, reason: 'Reviewed V3 board interval.' }, reviewStatus: 'EDITORIAL_SELECTION_REVIEWED', unresolved: ['Confirm visual legibility and final audiovisual alignment before delivery.'] });
    plan.passages.push({ mode: 'board', start, end, boardId: board.id, sourceSegments, camera: 'hidden-for-V3' });
    plan.opportunities.push({ sourceSegmentIds: sourceSegments.map(s => s.id), start, end, selectedBoardId: board.id, selectionMode: 'explicit-reviewed', unresolved: [] });
    previous = end;
  }
  presenter(previous, plan.duration);
  plan.selectionMode = 'explicit-reviewed';
  plan.methodology.method = 'Reviewed design-brief decisions, validated against the existing catalog; no heuristic reselection.';
  plan.workflowHandoff.stage = 'board-review';
  plan.workflowHandoff.editorialSelectionsReviewed = true;
  plan.workflowHandoff.readyForNextPhase = true;
  plan.workflowHandoff.executionContract = { target: 'existing reelsStudio preview API', sceneSequence: ['await setBoard(boardId)', 'setStyle(styleId)', 'setParameters(parameters)'], localTime: 'finalCutSeconds - scene.start', presenterIntervals: 'passages where mode=presenter', rendererConnected: false };
  return plan;
}

function createPlan({ catalog, originalCatalog, transcript, catalogPath, transcriptPath, outputPath, styleId, reviewedSelections, reviewedSelectionsPath }) {
  const segments = parseTranscript(transcript);
  const timed = segments.every(s => Number.isFinite(s.start));
  const duration = timed ? (transcript.duration ?? segments.at(-1).end) : null;
  if (timed && (!Number.isFinite(duration) || duration < segments.at(-1).end || duration <= 0)) throw Error('Invalid transcript duration');
  const style = catalog.styles.find(s => s.id === (styleId || catalog.defaultStyleId));
  if (!style) throw Error('Style not registered');
  const knownOriginals = new Set(originalCatalog.map(b => b.file));
  const eligible = catalog.boards.filter(b => knownOriginals.has(path.basename(b.source)) && compatible(catalog, b, style));
  const relative = file => path.relative(path.dirname(outputPath), file).split(path.sep).join('/');
  const plan = {
    version: 1, status: 'DRAFT_REVIEW_REQUIRED', width: 1080, height: 1920, fps: '24000/1001', duration,
    clock: transcript.clock, timingStatus: timed ? 'SUPPLIED_SEGMENT_TIMESTAMPS' : 'TIMING PENDING',
    narrationPolicy: 'Exact transcript references only. A source segment may be referenced by several visual passages; never duplicate or regenerate its audio.',
    methodology: { role: 'agents/design.md', prompt: 'templates/design/prompts/transcript-to-brief.md', brief: 'templates/design-brief.md', selector: 'templates/design/animated/index.html', timelineSchema: 'schemas/board-timeline.schema.json', adapter: 'tools/plan_editorial.cjs', method: 'Deterministic rhetorical cues plus original title search and catalog metadata ranking; candidate suggestions, not an autonomous editorial agent.' },
    provenance: { catalog: relative(catalogPath), catalogSHA256: hash(fs.readFileSync(catalogPath)), transcript: relative(transcriptPath), transcriptSHA256: hash(fs.readFileSync(transcriptPath)), synthetic: transcript.clock === 'synthetic-demo' },
    styleId: style.id, scenes: [], passages: [], opportunities: [],
    workflowHandoff: { stage: 'design', cutApproved: false, boardsApproved: false, rendererReady: false, requiresWordAlignment: timed, parameterApplication: 'index.html reelsStudio.setBoard / setStyle / setParameters; preview only', limitations: ['The original renderer does not apply scene parameters or composite presenter passages. This is a design handoff, not a render-ready timeline.', 'Only V3 is currently compatible; presenter remains on camera whenever no board is assigned.', 'Review content, timing and boards before motion or delivery. No audio, sources or HTML are changed.'] }
  };
  if (reviewedSelections !== undefined) {
    if (!reviewedSelections || typeof reviewedSelections !== 'object' || Array.isArray(reviewedSelections)) throw Error('Reviewed selections must be an object');
    if (reviewedSelectionsPath) {
      const source = reviewedSelections.sourceBrief;
      if (!source || typeof source.file !== 'string' || typeof source.sha256 !== 'string') throw Error('Reviewed selections require a sourceBrief file and SHA256');
      const briefPath = path.resolve(path.dirname(reviewedSelectionsPath), source.file);
      if (hash(fs.readFileSync(briefPath)) !== source.sha256) throw Error('Source brief SHA256 mismatch');
      plan.provenance.reviewedSelections = relative(reviewedSelectionsPath);
      plan.provenance.reviewedSelectionsSHA256 = hash(fs.readFileSync(reviewedSelectionsPath));
      plan.provenance.sourceBrief = relative(briefPath);
      plan.provenance.sourceBriefSHA256 = source.sha256;
    }
    return applyReviewedSelections(plan, reviewedSelections, { catalog, eligible, segments, style, relative, catalogPath });
  }
  let cursor = 0;
  const presenter = (start, end, segment, reason) => {
    if (timed && end <= start) return;
    plan.passages.push({ mode: 'presenter', start, end, sourceSegmentId: segment?.id || null, narration: segment?.text || null, narrationRange: segment ? { start: segment.start ?? null, end: segment.end ?? null } : null, reason, camera: 'fullscreen' });
  };
  for (const segment of segments) {
    if (timed && segment.start > cursor) presenter(cursor, segment.start, null, 'Conservar al presentador entre pasajes con transcripción.');
    const candidates = [];
    for (const board of eligible) {
      const content = propose(board, segment);
      if (!content) continue;
      validateParameters(board, content.parameters);
      const query = new Set(words(segment.text));
      // The original gallery's substring title filter is retained as one ranking signal.
      const title = normalize(board.title);
      const titleMatches = [...query].filter(w => w.length > 3 && title.includes(w));
      const meta = new Set(words([...board.tags, board.educationalPurpose].join(' ')));
      const matches = [...query].filter(w => w.length > 3 && meta.has(w));
      const fit = timed && segment.end - segment.start >= board.duration;
      candidates.push({ board, content, fit, score: content.strength + Math.min(4, matches.length) + Math.min(2, titleMatches.length), matches, titleMatches });
    }
    candidates.sort((a, b) => b.score - a.score || a.board.duration - b.board.duration || a.board.id.localeCompare(b.board.id));
    const chosen = candidates.find(c => c.fit);
    plan.opportunities.push({ sourceSegmentId: segment.id, narration: segment.text, candidates: candidates.map(c => ({ boardId: c.board.id, score: c.score, duration: c.board.duration, durationFits: c.fit, matchedMetadata: c.matches, originalTitleSearchMatches: c.titleMatches, reason: c.content.takeaway })), selectedBoardId: chosen?.board.id || null, unresolved: !timed ? ['TIMING PENDING: no se inventan tiempos.'] : candidates.length && !chosen ? ['El pasaje no permite completar el ciclo original del board. Se conserva al presentador.'] : !chosen ? ['No se encontró apoyo compatible con la estructura y los parámetros verificados; no se fuerzan cifras o gráficos fijos.'] : [] });
    if (!chosen) {
      presenter(timed ? segment.start : null, timed ? segment.end : null, segment, !timed ? 'TIMING PENDING' : 'Sin apoyo gráfico necesario o compatible.');
    } else {
      const { board, content } = chosen;
      const start = segment.start, end = Number((start + board.duration).toFixed(6));
      const scene = { boardId: board.id, start, end, file: relative(path.resolve(path.dirname(catalogPath), board.path)), styleId: style.id, layout: board.defaultLayout, parameters: content.parameters, sourceSegmentId: segment.id, narration: segment.text, narrationRange: { start: segment.start, end: segment.end }, takeaway: content.takeaway, rationale: { intent: content.intent, tags: board.tags, educationalPurpose: board.educationalPurpose, score: chosen.score, nativeDuration: board.duration, durationPolicy: 'One native catalog cycle, no retiming or new animation.' }, evidence: { status: transcript.clock === 'synthetic-demo' ? 'SYNTHETIC_EXAMPLE' : content.data ? 'NEEDS_SOURCE_REVIEW' : 'CONCEPTUAL', data: content.data, source: relative(transcriptPath), segmentId: segment.id }, camera: { visible: false, reason: 'V3 full board; presenter returns outside this interval.' }, assetsNeeded: [], unresolved: ['Revisar legibilidad y alineación con palabras de la voz final.'], reviewStatus: 'DRAFT' };
      plan.scenes.push(scene);
      plan.passages.push({ mode: 'board', start, end, boardId: board.id, sourceSegmentId: segment.id, narration: segment.text, camera: 'hidden-for-V3' });
      if (end < segment.end) presenter(end, segment.end, segment, 'Regreso al presentador tras el ciclo nativo, sin repetir el board.');
    }
    if (timed) cursor = segment.end;
  }
  if (timed && cursor < duration) presenter(cursor, duration, null, 'Mantener al presentador al final del video.');
  return plan;
}

function main(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) { if (!/^--(catalog|transcript|output|style|selections)$/.test(argv[i]) || !argv[i + 1]) throw Error('Usage: node tools/plan_editorial.cjs --transcript INPUT.json --output PLAN.json [--catalog catalog.json] [--style ID] [--selections REVIEWED.json]'); args[argv[i].slice(2)] = argv[i + 1]; }
  if (!args.transcript || !args.output) throw Error('Both --transcript and --output are required');
  const catalogPath = path.resolve(args.catalog || path.join(ROOT, 'reels-educativo/catalog.json'));
  const transcriptPath = path.resolve(args.transcript), outputPath = path.resolve(args.output);
  if (fs.existsSync(outputPath)) throw Error('Output exists; choose a new candidate plan filename.');
  const reviewedSelectionsPath = args.selections ? path.resolve(args.selections) : undefined;
  const reviewedSelections = reviewedSelectionsPath ? JSON.parse(fs.readFileSync(reviewedSelectionsPath, 'utf8')) : undefined;
  const plan = createPlan({ catalog: JSON.parse(fs.readFileSync(catalogPath, 'utf8')), originalCatalog: JSON.parse(fs.readFileSync(path.join(ROOT, 'templates/design/animated/catalog.json'), 'utf8')), transcript: JSON.parse(fs.readFileSync(transcriptPath, 'utf8')), catalogPath, transcriptPath, outputPath, styleId: args.style, reviewedSelections, reviewedSelectionsPath });
  fs.mkdirSync(path.dirname(outputPath), { recursive: true });
  fs.writeFileSync(outputPath, JSON.stringify(plan, null, 2) + '\n', { flag: 'wx' });
  console.log(`${plan.scenes.length} boards, ${plan.passages.filter(p => p.mode === 'presenter').length} presenter passages -> ${outputPath}`);
}
if (require.main === module) { try { main(process.argv.slice(2)); } catch (error) { console.error(error.message); process.exitCode = 1; } }
module.exports = { createPlan, parseTranscript, validateParameters, compatible, propose };
