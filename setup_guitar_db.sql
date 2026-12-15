--cd C:\Users\Admin\OneDrive\Desktop\New folder

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    login VARCHAR(30) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name VARCHAR(80) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS courses (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(80) UNIQUE NOT NULL,
    title VARCHAR(120) NOT NULL,
    level VARCHAR(40) NOT NULL,
    description TEXT NOT NULL,
    sort_order INT NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS lessons (
    id SERIAL PRIMARY KEY,
    course_id INT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    lesson_number INT NOT NULL,
    title VARCHAR(140) NOT NULL,
    summary VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    practice_tip TEXT NOT NULL DEFAULT '',
    UNIQUE (course_id, lesson_number)
);

CREATE TABLE IF NOT EXISTS lesson_progress (
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id INT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    completed_at TIMESTAMP NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS chords_and_tabs (
    id SERIAL PRIMARY KEY,
    title VARCHAR(140) NOT NULL,
    item_type VARCHAR(20) NOT NULL CHECK (item_type IN ('chord', 'tab')),
    difficulty VARCHAR(30) NOT NULL DEFAULT 'Beginner',
    tuning VARCHAR(40) NOT NULL DEFAULT 'Standard (E A D G B E)',
    notation TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);

INSERT INTO courses (slug, title, level, description, sort_order)
VALUES
    (
        'guitar-basics',
        'Guitar Basics for Beginners',
        'Beginner',
        'Posture, pick control, clean fretting, and your first songs.',
        1
    ),
    (
        'open-chords-and-strumming',
        'Open Chords & Rhythm Strumming',
        'Beginner',
        'Essential open chords, smooth chord transitions, and steady down-up grooves.',
        2
    ),
    (
        'riffs-and-power-chords',
        'Riffs, Power Chords & Alternate Picking',
        'Intermediate',
        'Movable two-finger power chords, palm muting, and single-string riffs.',
        3
    )
ON CONFLICT (slug) DO NOTHING;

INSERT INTO lessons (course_id, lesson_number, title, summary, content, practice_tip)
SELECT
    c.id,
    v.lesson_number,
    v.title,
    v.summary,
    v.content,
    v.practice_tip
FROM courses c
JOIN (
    VALUES
        (
            'guitar-basics',
            1,
            'Posture & Holding the Guitar',
            'Sit with balanced weight, relaxed shoulders, and easy reach.',
            'Keep your back straight without stiffening your shoulders. Rest the guitar body comfortably on your leg so your fretting hand moves freely up and down the neck without twisting your wrist.',
            'Check your posture in a mirror for 2 minutes before playing.'
        ),
        (
            'guitar-basics',
            2,
            'Right Hand: Pick & Finger Control',
            'Clean attack and steady volume on every stroke.',
            'Hold the pick lightly between your thumb and index finger with just a short tip exposed. Practice even downstrokes across open strings while keeping your forearm relaxed.',
            'Start slowly and focus on matching volume across strings.'
        ),
        (
            'guitar-basics',
            3,
            'Left Hand: Fretting Close to the Fret',
            'Clear notes without string buzz or accidental muting.',
            'Place your fingertip just behind the metal fret wire—never on top of the fret itself. Arch your fingers so neighboring strings stay open and ring clearly.',
            'Pluck each fretted string individually to spot buzz early.'
        ),
        (
            'open-chords-and-strumming',
            1,
            'Em, Am, and E Major Shapes',
            'Learn minor and major open shapes with strong bass roots.',
            'Start with E minor (Em) and A minor (Am), then compare E major. Notice how Am and E major share the exact same finger shape shifted by one string set.',
            'Lift and place the chord shape together rather than one finger at a time.'
        ),
        (
            'open-chords-and-strumming',
            2,
            'C Major & G Major Transitions',
            'Switch smoothly between bright major open chords.',
            'Practice moving between C major and G major while keeping your fingers close to the fretboard. Look ahead to your anchor finger before the beat changes.',
            'Do 1-minute slow switches between C and G without stopping rhythm.'
        ),
        (
            'open-chords-and-strumming',
            3,
            'Down-Up Strumming & Groove',
            'Build steady eighth-note strumming without losing time.',
            'Keep your right hand moving continuously down on beats and up between beats, letting some upstrokes miss the strings when the rhythm calls for space.',
            'Keep your hand motion loose from the elbow and wrist.'
        ),
        (
            'riffs-and-power-chords',
            1,
            'Movable Power Chords (5th Chords)',
            'Play punchy two- or three-note chords anywhere on the neck.',
            'Place your index finger on the root note (6th or 5th string) and your ring or pinky finger two frets higher on the next string. Mute unused strings lightly.',
            'Slide the exact same shape up and down the neck while keeping fingers curved.'
        ),
        (
            'riffs-and-power-chords',
            2,
            'Palm Muting for Tighter Riffs',
            'Control sustain and add punch to low-string rhythms.',
            'Rest the edge of your picking hand lightly near the bridge—not too far forward where notes die completely. Adjust pressure until you get a tight, percussive thump.',
            'Alternate 4 palm-muted notes with 2 open notes.'
        )
) AS v(course_slug, lesson_number, title, summary, content, practice_tip)
    ON c.slug = v.course_slug
ON CONFLICT (course_id, lesson_number) DO NOTHING;

INSERT INTO chords_and_tabs (title, item_type, difficulty, tuning, notation, notes)
SELECT
    v.title,
    v.item_type,
    v.difficulty,
    v.tuning,
    v.notation,
    v.notes
FROM (
    VALUES
        (
            'E Minor (Em) Open Chord',
            'chord',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|---0---|\nB|---0---|\nG|---0---|\nD|---2---|\nA|---2---|\nE|---0---|',
            'Strum all 6 strings. Middle finger on A2, ring finger on D2.'
        ),
        (
            'A Minor (Am) Open Chord',
            'chord',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|---0---|\nB|---1---|\nG|---2---|\nD|---2---|\nA|---0---|\nE|---x---|',
            'Strum from the A string down. Index B1, middle D2, ring G2.'
        ),
        (
            'C Major (C) Open Chord',
            'chord',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|---0---|\nB|---1---|\nG|---0---|\nD|---2---|\nA|---3---|\nE|---x---|',
            'Avoid the low E string. Keep fingers arched so open G and high E ring.'
        ),
        (
            'G Major (G) Open Chord',
            'chord',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|---3---|\nB|---0---|\nG|---0---|\nD|---0---|\nA|---2---|\nE|---3---|',
            'Full open G voicing across all 6 strings. Middle A2, ring E3, pinky e3.'
        ),
        (
            'D Major (D) Open Chord',
            'chord',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|---2---|\nB|---3---|\nG|---2---|\nD|---0---|\nA|---x---|\nE|---x---|',
            'Strum the top 4 strings (D, G, B, e). Open D is your root.'
        ),
        (
            'A5 Power Chord (Movable)',
            'chord',
            'Intermediate',
            'Standard (E A D G B E)',
            E'e|-------|\nB|-------|\nG|-------|\nD|---7---|\nA|---5---|\nE|-------|\n(Root A on 5th fret, 6th string = E5 at 0 or fret 7)',
            'Index on 5th fret (A string), ring on 7th fret (D string). Mute other strings.'
        ),
        (
            'Open Chord Progression (Em - C - G - D)',
            'tab',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|---0-------0-------3-------2---|\nB|---0-------1-------0-------3---|\nG|---0-------0-------0-------2---|\nD|---2-------2-------0-------0---|\nA|---2-------3-------2-----------|\nE|---0---------------3-----------|',
            'Four common open chords—great for practicing smooth changes on each bar.'
        ),
        (
            'Alternate Picking Warmup (1-2-3-4)',
            'tab',
            'Beginner',
            'Standard (E A D G B E)',
            E'e|-------------------1-2-3-4-|\nB|---------------1-2-3-4-----|\nG|-----------1-2-3-4---------|\nD|-------1-2-3-4-------------|\nA|---1-2-3-4-----------------|\nE|-1-2-3-4-------------------|',
            'Alternate down and up strokes across strings with one finger per fret.'
        )
) AS v(title, item_type, difficulty, tuning, notation, notes)
WHERE NOT EXISTS (
    SELECT 1 FROM chords_and_tabs existing WHERE existing.title = v.title
);
