export const PROBLEM_STATEMENTS = [
  {
    id: 'scattered',
    title: 'Scattered Study Materials',
    detail: 'Study materials are spread across different websites and disconnected PDFs.',
  },
  {
    id: 'long-lectures',
    title: 'Multi-Hour Video Lectures',
    detail: 'YouTube lectures can take several hours just to cover a single syllabus topic.',
  },
  {
    id: 'poor-notes',
    title: 'Unstructured Notes',
    detail: 'Available notes are often too complicated, incomplete, or poorly structured.',
  },
  {
    id: 'pyq-hunt',
    title: 'Slow PYQ Discovery',
    detail: 'Finding previous-year questions (PYQs) and understanding their solutions takes time.',
  },
  {
    id: 'revision-gaps',
    title: 'Hard-to-Prioritize Revision',
    detail: 'Students struggle to identify important topics and revise effectively before exams.',
  },
  {
    id: 'manual-work',
    title: 'Manual Note-Making Overhead',
    detail: 'Creating personalized, exam-oriented study material manually is time-consuming.',
  },
]

export const CORE_PHILOSOPHY = [
  {
    number: '01',
    title: 'Understand instead of memorizing',
    description: 'Every topic starts from fundamentals so concepts stick beyond rote learning.',
  },
  {
    number: '02',
    title: 'Learn without unnecessarily long lectures',
    description: 'Get straight to clear explanations, examples, and diagrams in minutes.',
  },
  {
    number: '03',
    title: 'Prepare according to the actual syllabus',
    description: 'Stay strictly aligned with your university units and exam boundaries.',
  },
  {
    number: '04',
    title: 'Revise without searching multiple resources',
    description: 'Keep explanations, PYQs, and revision material organized in one textbook.',
  },
]

export const TARGET_USERS = [
  {
    tier: 'Primary Users',
    title: 'College Students',
    badge: 'Core Audience',
    presetName: 'AKTU B.Tech 3rd Year — Sem 5',
    presetTrack: 'AKTU / B.Tech Semester Exam',
    presetSubject: 'Database Management System',
    description: 'Built around real university syllabi and semester exam structures.',
    points: [
      'AKTU and other university students',
      'B.Tech students across technical branches',
      'Students preparing for semester examinations',
      'Students studying core technical subjects',
    ],
  },
  {
    tier: 'Secondary Users',
    title: 'Exam Aspirants & Self-Learners',
    badge: 'Extended Audience',
    presetName: 'GATE & Placement Core CS',
    presetTrack: 'Competitive Exam',
    presetSubject: 'DBMS & Operating Systems',
    description: 'Ideal for structured revision when preparing beyond a single semester.',
    points: [
      'Competitive examination aspirants',
      'Students preparing for placement assessments',
      'Self-learners who want structured learning material',
    ],
  },
]

export const CORE_JOURNEY_STEPS = [
  { step: 1, label: 'Student opens Notebook', activeInPhase: true },
  { step: 2, label: 'Creates a new notebook', activeInPhase: true },
  { step: 3, label: 'Uploads a syllabus PDF', activeInPhase: true },
  { step: 4, label: 'System extracts subjects, units and topics', activeInPhase: false },
  { step: 5, label: 'Student reviews the extracted syllabus', activeInPhase: false },
  { step: 6, label: 'Student selects a subject or unit', activeInPhase: false },
  { step: 7, label: 'AI generates structured study notes', activeInPhase: false },
  { step: 8, label: 'Student reads explanations, examples and diagrams', activeInPhase: false },
  { step: 9, label: 'Student practices questions and PYQs', activeInPhase: false },
  { step: 10, label: 'Student revises using summaries and revision tools', activeInPhase: false },
]

export const SAMPLE_SYLLABUS_FILE = {
  name: 'AKTU_BTech_3rdYear_DBMS_Syllabus.pdf',
  sizeLabel: '428 KB',
  format: 'PDF',
  inputLabel: 'AKTU B.Tech 3rd Year — Database Management System syllabus',
}

export const SAMPLE_EXTRACTION_PREVIEW = {
  subject: 'Database Management System',
  unit: 'Unit 1: Introduction to DBMS',
  topics: [
    'Topic 1: Database Fundamentals',
    'Topic 2: Database Architecture',
    'Topic 3: Data Models',
    'Topic 4: ER Model',
  ],
}

export const TRACK_OPTIONS = [
  'AKTU / B.Tech Semester Exam',
  'University Examination',
  'Competitive Exam',
  'Placement Assessment',
  'Self-Learning',
]
