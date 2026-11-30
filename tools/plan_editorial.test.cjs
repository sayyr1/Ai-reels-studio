'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createPlan, parseTranscript, validateParameters, propose } = require('./plan_editorial.cjs');
const root = path.resolve(__dirname, '..');
const catalogPath = path.join(root, 'reels-educativo/catalog.json');
const catalog = JSON.parse(fs.readFileSync(catalogPath, 'utf8'));
const originalCatalog = JSON.parse(fs.readFileSync(path.join(root, 'templates/design/animated/catalog.json'), 'utf8'));
const options = { catalog, originalCatalog, catalogPath, transcriptPath: catalogPath, outputPath: path.join(root, '.local/test/plan.json') };
const transcript = segments => ({ clock: 'synthetic-demo', segments });
const fixtures = {
  P196Kinetic: 'Ahorra $20 cada semana.',
  D53Steps: 'Primero, conoce tus ingresos. Segundo, ordena tus gastos. Tercero, separa tu ahorro. Cuarto, revisa cada mes.',
  C241ChartFocus: 'Ahorras $100 al mes: enero, febrero, marzo, abril y mayo. Total $500, sin intereses.',
  P197MaskReveal: 'Cada peso, que ahorras, cuenta.',
  P198Odometer: 'Ejemplo: gastas $0,40 cada día.',
  P237Highlighter: 'No ahorres; lo que sobra; aparta primero; tu ahorro.',
  P228CrossOut: 'En vez de lo quiero, mejor lo planifico.',
  H144MythFact: 'Mito: ahorrar exige ganar mucho. Realidad: empieza con una cantidad sostenible.',
  C249VersusCards: 'Sin presupuesto, gastas $120. Con presupuesto, gastas $80.',
  C245NodeGraph: 'El recorrido del ingreso contempla gastos, ahorro, balance y meta.',
  H145Recap: 'En resumen: registra tus gastos; separa tu ahorro; revisa tu progreso.',
  D45Numbers: 'Ejemplo: 68% del ingreso en gastos, 3 metas y $400 de reserva.',
  C108Waterfall: 'Precio $10, envío $4, cupón $3, descuento $1,50, total de compra $9,50.',
  D44Line: 'Avance del ahorro hacia una meta.',
  C244Receipt: 'Café $2, transporte $3, almuerzo $8, merienda $2; total $15.'
};
test('all 15 real IDs have content mappings restricted to verified bindings', () => {
  assert.equal(catalog.boards.length, 15);
  for (const board of catalog.boards) {
    const segment = { text: fixtures[board.id], visualData: { source: 'synthetic-test-fixture', progressPercent: [7.14, 14.29, 21.43, 35.71, 57.14, 78.57, 92.86] } };
    const proposal = propose(board, segment);
    assert.ok(proposal, board.id);
    validateParameters(board, proposal.parameters);
  }
});
test('candidate uses real paths, a complete non-overlapping camera/board schedule and original timeline envelope', () => {
  const input = transcript([{ id: 'intro', start: 0, end: 4, text: 'Tu situación personal es el punto de partida.' }, { id: 'steps', start: 4, end: 14, text: fixtures.D53Steps }, { id: 'receipt', start: 18, end: 31, text: fixtures.C244Receipt }, { id: 'recap', start: 35, end: 50, text: fixtures.H145Recap }]);
  input.duration = 54;
  const plan = createPlan({ ...options, transcript: input });
  assert.deepEqual(plan.scenes.map(s => s.boardId), ['D53Steps', 'C244Receipt', 'H145Recap']);
  assert.deepEqual(plan.scenes.map(s => [s.start, s.end]), [[4, 13], [18, 30], [35, 49]]);
  const schema = JSON.parse(fs.readFileSync(path.join(root, 'schemas/board-timeline.schema.json'), 'utf8'));
  schema.required.forEach(key => assert.ok(Object.hasOwn(plan, key)));
  assert.equal(plan.width, 1080); assert.equal(plan.height, 1920);
  let end = 0;
  for (const passage of plan.passages) { assert.equal(passage.start, end); assert.ok(passage.end > passage.start); end = passage.end; }
  assert.equal(end, 54);
  for (const scene of plan.scenes) assert.ok(fs.existsSync(path.resolve(path.dirname(options.outputPath), scene.file)));
  assert.equal(plan.workflowHandoff.rendererReady, false);
});
test('too-short or unsupported numerical claims keep the presenter', () => {
  const short = createPlan({ ...options, transcript: transcript([{ start: 0, end: 2, text: fixtures.D53Steps }]) });
  assert.equal(short.scenes.length, 0);
  const numeric = createPlan({ ...options, transcript: transcript([{ start: 0, end: 20, text: 'Tus inversiones rentan un 99% cada mes.' }]) });
  assert.equal(numeric.scenes.length, 0);
  const receipt = catalog.boards.find(b => b.id === 'C244Receipt');
  assert.equal(propose(receipt, { text: fixtures.C244Receipt.replace('$15', '$99') }), null);
});
test('rejects invented keys, wrong cardinality, impossible rows, overlapping times and source clocks', () => {
  const board = catalog.boards.find(b => b.id === 'P198Odometer');
  assert.throws(() => validateParameters(board, { amount: 10 }), /Unverified/);
  assert.throws(() => validateParameters(board, { digitRows: [21, 4, 0] }), /row/);
  assert.throws(() => validateParameters(board, { digitRows: [1] }), /cardinality/);
  assert.throws(() => parseTranscript({ clock: 'source-take', text: 'Texto.' }), /clock/);
  assert.throws(() => parseTranscript(transcript([{ start: 0, end: 5, text: 'Uno.' }, { start: 4, end: 7, text: 'Dos.' }])), /Overlapping/);
});
test('untimed text never acquires invented timestamps; original timed words are accepted', () => {
  const plan = createPlan({ ...options, transcript: { clock: 'final-cut', text: fixtures.D53Steps } });
  assert.equal(plan.duration, null); assert.equal(plan.timingStatus, 'TIMING PENDING'); assert.equal(plan.scenes.length, 0);
  assert.equal(plan.passages[0].start, null);
  assert.equal(parseTranscript({ clock: 'final-cut', words: [{ start: 0, end: 1, word: 'Hola.' }] })[0].text, 'Hola.');
});

const reviewedInput = () => ({
  reviewed: true, styleId: 'educativo-premium',
  selections: ['P197MaskReveal', 'P237Highlighter', 'P196Kinetic'].map((boardId, i) => ({
    boardId, start: [78.5, 105.501, 199.99][i], end: [86.8, 115.501, 210.79][i], layout: 'V3',
    parameters: Object.fromEntries(catalog.boards.find(b => b.id === boardId).parameters.map(p => [p.id, structuredClone(p.default)]))
  }))
});
const explicitOptions = () => ({ ...options, transcript: { clock: 'final-cut', duration: 211.904, segments: [{ id: 'source', start: 0, end: 211.879, text: 'Fuente de prueba sobre el contexto del consejo.' }] }, reviewedSelections: reviewedInput() });

test('reviewed selections preserve exact approved intervals, parameters, style and complete presenter coverage', () => {
  const input = explicitOptions(), plan = createPlan(input);
  assert.deepEqual(plan.scenes.map(s => [s.boardId, s.start, s.end]), [ ['P197MaskReveal', 78.5, 86.8], ['P237Highlighter', 105.501, 115.501], ['P196Kinetic', 199.99, 210.79] ]);
  assert.deepEqual(plan.scenes.map(s => s.parameters), input.reviewedSelections.selections.map(s => s.parameters));
  let end = 0;
  for (const passage of plan.passages) { assert.equal(passage.start, end); assert.ok(passage.end <= 211.904); end = passage.end; }
  assert.equal(end, 211.904);
  assert.equal(plan.passages.filter(p => p.mode === 'presenter').length, 4);
  assert.ok(plan.scenes.every(s => s.styleId === 'educativo-premium' && s.layout === 'V3'));
  assert.equal(plan.workflowHandoff.readyForNextPhase, true);
  assert.equal(plan.workflowHandoff.rendererReady, false);
});

test('reviewed mode rejects invalid IDs, layouts, parameters, timing, approval and style', () => {
  const cases = [
    x => { x.reviewedSelections.reviewed = false; },
    x => { x.reviewedSelections = null; },
    x => { x.reviewedSelections.selections[0].boardId = 'invented'; },
    x => { x.reviewedSelections.selections[0].layout = 'V2'; },
    x => { x.reviewedSelections.selections[0].parameters.invented = 'x'; },
    x => { x.reviewedSelections.selections[0].parameters.phrases = ['one']; },
    x => { x.reviewedSelections.selections[0].end = 80; },
    x => { x.reviewedSelections.selections[1].start = 85; },
    x => { x.reviewedSelections.selections[2].end = 211.905; },
    x => { x.reviewedSelections.selections[0].start = -1; },
    x => { x.reviewedSelections.selections[0].start = NaN; },
    x => { x.reviewedSelections.styleId = 'another-style'; },
    x => { x.reviewedSelections.selections[0].styleId = 'another-style'; }
  ];
  for (const mutate of cases) { const input = explicitOptions(); mutate(input); assert.throws(() => createPlan(input)); }
});

test('reviewed mode rejects untimed sources and mismatched brief provenance', () => {
  const untimed = explicitOptions(); untimed.transcript = { clock: 'final-cut', text: 'Sin tiempos.' };
  assert.throws(() => createPlan(untimed), /timed/);
  const provenance = explicitOptions();
  provenance.reviewedSelectionsPath = catalogPath;
  provenance.reviewedSelections.sourceBrief = { file: path.basename(catalogPath), sha256: 'bad-hash' };
  assert.throws(() => createPlan(provenance), /SHA256/);
});
