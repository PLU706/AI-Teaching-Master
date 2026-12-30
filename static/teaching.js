const el = (id) => document.getElementById(id);
let activeGuide = null;
let questionsData = '';
let busy = false;
const MAX_ANSWERS_LENGTH = 40000;

function show(id, visible) {
    el(id).style.display = visible ? '' : 'none';
}

function setBusy(value) {
    busy = value;
    for (const id of ['generateLessonBtn', 'askButton', 'retryQuestions']) {
        el(id).disabled = value;
    }
    const submit = el('submitAnswersBtn');
    if (submit) submit.disabled = value;
}

function status(message = '') {
    el('requestStatus').textContent = message;
}

function toggleGuidancePopup() {
    const popup = el('guidancePopup');
    const opening = popup.style.display === 'none';
    popup.style.display = opening ? 'flex' : 'none';
    const names = [el('guidanceText').value.trim() ? 'Text' : '', el('guidanceImage').files[0]?.name, el('guidancePdf').files[0]?.name].filter(Boolean);
    el('guidanceStatus').textContent = names.length ? 'Selected: ' + names.join(', ') + '. Generate a new lesson to apply changes.' : 'Optional: add text, image or PDF guidance.';
}

function clearGuidance() {
    el('guidanceText').value = '';
    el('guidanceImage').value = '';
    el('guidancePdf').value = '';
    el('guidanceStatus').textContent = 'Reference material cleared. Generate a new lesson to apply changes.';
}

function selectGuide() {
    const level = el('levelInput');
    const difficulty = el('difficultyInput');
    const count = el('questionCountInput');
    const guide = {
        level: level.value,
        levelLabel: level.selectedOptions[0]?.textContent.trim(),
        difficulty: difficulty.value,
        difficultyLabel: difficulty.selectedOptions[0]?.textContent.trim(),
        questionCount: Number(count.value),
        topic: el('topicInput').value.trim(),
        text: el('guidanceText').value.trim(),
        image: el('guidanceImage').files[0],
        pdf: el('guidancePdf').files[0]
    };
    if (!guide.topic) throw new Error('Enter a topic first.');
    if (!guide.levelLabel || !guide.difficultyLabel) throw new Error('Select an education level and difficulty.');
    if (!Number.isInteger(guide.questionCount) || guide.questionCount < 1 || guide.questionCount > count.options.length) throw new Error('Select a valid question count.');
    if (guide.image && guide.image.size > 5 * 1024 * 1024) throw new Error('Image exceeds 5 MB.');
    if (guide.pdf && guide.pdf.size > 10 * 1024 * 1024) throw new Error('PDF exceeds 10 MB.');
    if ((guide.image?.size || 0) + (guide.pdf?.size || 0) > 12 * 1024 * 1024) throw new Error('Image and PDF combined exceed 12 MB.');
    return Object.freeze(guide);
}

async function request(path, guide, extra = {}) {
    const body = new FormData();
    body.append('topic', guide.topic);
    body.append('level', guide.level);
    body.append('difficulty', guide.difficulty);
    body.append('question_count', String(guide.questionCount));
    body.append('guidance_text', guide.text);
    if (guide.image) body.append('guidance_image', guide.image);
    if (guide.pdf) body.append('guidance_pdf', guide.pdf);
    Object.entries(extra).forEach(([key, value]) => body.append(key, value));
    const response = await fetch(path, {method: 'POST', body, credentials: 'same-origin'});
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.error || 'Request failed. Please retry.');
    return result;
}

// Only sanitized server-rendered Markdown is inserted as HTML.
// The heading and question text use textContent because they may contain arbitrary user or model text.
function rendered(id, label, html) {
    const target = el(id);
    target.replaceChildren();
    const heading = document.createElement('h3');
    heading.textContent = label;
    const content = document.createElement('div');
    content.innerHTML = html;
    target.append(heading, content);
}

async function generateLesson() {
    if (busy) return;
    status();
    let guide;
    try { guide = selectGuide(); } catch (error) { status(error.message); return; }
    setBusy(true);
    activeGuide = null;
    el('activeSettings').textContent = '';
    questionsData = '';
    el('lessonContent').replaceChildren();
    el('questionsContent').replaceChildren();
    el('answer').replaceChildren();
    el('questionInput').value = '';
    el('gradingResult').replaceChildren();
    show('gradingResult', false);
    show('answerSection', false);
    show('retryQuestions', false);
    show('lessonLoader', true);
    show('questionsLoader', false);
    try {
        const data = await request('/generate_lesson', guide);
        rendered('lessonContent', 'Lesson: ' + guide.topic, data.lesson);
        activeGuide = guide;
        el('activeSettings').textContent = 'Active lesson: ' + guide.levelLabel + ' · ' + guide.difficultyLabel + ' · ' + guide.questionCount + ' practice question' + (guide.questionCount === 1 ? '' : 's');
        show('answerSection', true);
        show('lessonLoader', false);
        await generateQuestions();
    } catch (error) {
        status(error.message);
        if (activeGuide) show('retryQuestions', true);
    } finally {
        show('lessonLoader', false);
        show('questionsLoader', false);
        setBusy(false);
    }
}

async function generateQuestions() {
    show('retryQuestions', false);
    show('questionsLoader', true);
    const data = await request('/generate_questions', activeGuide);
    const questions = data.question_items;
    if (!Array.isArray(questions) || questions.length !== activeGuide.questionCount || questions.some(q => typeof q !== 'string' || !q.trim())) {
        throw new Error('The model did not return exactly ' + activeGuide.questionCount + ' numbered questions. Retry questions.');
    }
    questionsData = questions.map((q, index) => 'Q' + (index + 1) + '. ' + q).join('\n');
    const target = el('questionsContent');
    const heading = document.createElement('h3');
    heading.textContent = 'Questions (' + questions.length + ')';
    const answerLimit = Math.min(7500, Math.floor((MAX_ANSWERS_LENGTH - 100) / questions.length));
    const note = document.createElement('p');
    note.className = 'settings-note';
    note.textContent = 'Maximum ' + answerLimit.toLocaleString('en-US') + ' characters per answer.';
    target.replaceChildren(heading, note);
    questions.forEach((question, index) => {
        const wrapper = document.createElement('div');
        wrapper.className = 'question';
        const paragraph = document.createElement('p');
        paragraph.textContent = 'Q' + (index + 1) + '. ' + question;
        const box = document.createElement('textarea');
        box.id = 'q' + index;
        box.rows = 5;
        box.maxLength = answerLimit;
        box.setAttribute('aria-label', 'Answer to Q' + (index + 1));
        const area = document.createElement('div');
        area.className = 'textarea-container';
        area.append(box);
        wrapper.append(paragraph, area);
        target.append(wrapper);
    });
    const button = document.createElement('button');
    button.id = 'submitAnswersBtn';
    button.textContent = 'Submit Answers';
    button.onclick = submitAnswers;
    button.disabled = busy;
    target.append(button);
}

async function retryQuestions() {
    if (busy || !activeGuide) return;
    setBusy(true);
    status();
    try { await generateQuestions(); }
    catch (error) { status(error.message); show('retryQuestions', true); }
    finally { show('questionsLoader', false); setBusy(false); }
}

async function askQuestion() {
    if (busy || !activeGuide) return;
    const question = el('questionInput').value.trim();
    if (!question) { status('Enter a question first.'); return; }
    setBusy(true);
    status();
    show('answerLoader', true);
    try {
        const data = await request('/answer_question', activeGuide, {question});
        rendered('answer', 'Answer: ' + activeGuide.topic, data.answer);
    } catch (error) { status(error.message); }
    finally { show('answerLoader', false); setBusy(false); }
}

async function submitAnswers() {
    if (busy || !activeGuide || !questionsData) return;
    const answers = [...document.querySelectorAll('.question textarea')]
        .map((box, index) => 'Q' + (index + 1) + ': ' + (box.value.trim() || 'Not answered')).join('\n\n');
    if (answers.length > MAX_ANSWERS_LENGTH) { status('Answers are too long in total. Shorten them and retry.'); return; }
    setBusy(true);
    status();
    el('gradingResult').textContent = 'Grading answers…';
    show('gradingResult', true);
    try {
        const data = await request('/grade_answers', activeGuide, {answers, questions: questionsData});
        rendered('gradingResult', 'Grading result: ' + activeGuide.topic, data.grading_result);
    } catch (error) {
        show('gradingResult', false);
        status(error.message);
    } finally { setBusy(false); }
}
