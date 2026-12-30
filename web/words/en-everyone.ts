/** Words that everyone meets: messages from HQ, tips, help and privacy. Part of en.ts. */
export const everyone = {
  notices: {
    closed: 'BRAINS is closed for a short time',
    safe: 'Your saved work is safe. This page opens by itself when we are back.',
    adminsOnly: 'BRAINS is closed to everyone but admins. They read this:',
    announcements: 'Announcements',
    hideThis: 'Hide this message',
    noNew:
      'We are not taking new accounts just now. If you already have one, you can still sign in.',
    invited: 'New accounts are by invitation just now. Use the email address that was invited.',
  },
  tips: {
    title: 'Tips',
    tip: 'Tip',
    next: 'Next tip',
    previous: 'Previous tip',
    pause: 'Pause tips',
    go: 'Go on with tips',
  },
  looking: {
    bar: 'Observation only. You are looking. Nothing can be changed.',
    back: 'Back to HQ',
    projects: 'All accounts in HQ',
    writes: 'You are only looking, so nothing was changed.',
  },
  world: {
    pause: 'Pause battle',
    go: 'Go on with battle',
    hide: 'Hide battle',
    show: 'Show battle',
  },
  footer: {
    label: 'Help and privacy',
    help: 'Field manual: get help',
    privacy: 'Privacy notice',
    signUp: 'How we look after your details:',
    newTab: 'opens in a new tab',
  },
  help: {
    title: 'Field manual',
    line: 'Get help from the people who run BRAINS',
    ask: 'What do you need help with?',
    hint: 'Say what you tried and what happened. Never write a password here.',
    none: 'Write your question first.',
    send: 'Send',
    sent: 'Copy that. We have your message. The answer will appear on this page.',
    yours: ['Radio log', 'Your questions'],
    noneYet: 'Radio silence. You have not asked anything yet.',
    you: 'You asked',
    answer: 'Answer',
    waiting: 'Stand by. Not answered yet. Look here again later.',
  },
  privacy: {
    title: 'Privacy notice',
    line: 'What BRAINS keeps, and who can see it',
    home: 'Go to BRAINS',
    parts: [
      {
        title: 'Who can see your work',
        body: [
          'The owner of BRAINS can open and read any project, including its documents, versions, rules and exported files. The owner can only look. BRAINS does not let the owner change your work from there, and it records when a project was opened in this way.',
          'Other people who help run BRAINS can see your name, your email address, when you signed in and what you ask on the help page. They cannot open your projects.',
          'Other researchers cannot see your projects.',
        ],
      },
      {
        title: 'What we keep',
        body: [
          'Your name, your email address, and your projects with everything you put in them.',
          'Your password is kept only in a scrambled form that nobody can read, not even the owner.',
          'Another company, Resend, delivers our emails. It gets your email address and the text of each email.',
        ],
      },
      {
        title: 'What is sent to the AI',
        body: [
          'BRAINS uses Claude, an AI service of the company Anthropic. When you start a check, practice marking, a solution or a draft, BRAINS sends it the text of your document, the parts of your research, the sources and the comment you are working on. Nothing is sent before you start one.',
          'The text reaches Anthropic through another company, OpenRouter. BRAINS tells OpenRouter to pass it on to Anthropic only, and to nobody who would train an AI with it. OpenRouter may keep the text to prevent abuse or because the law asks for it. It also sorts a few texts by topic, and says that it does so without knowing whose they are.',
          'BRAINS adds no name or email address. If a name stands in your document, for example on its first page, it is sent with the text.',
          'Anthropic is in the United States and keeps what was sent for up to 30 days, or longer if its safety rules or the law ask for it.',
          'Please do not put raw survey answers, or anything that shows who took part in your study, in a document that you check.',
        ],
      },
      {
        title: 'When you look for sources',
        body: [
          'BRAINS asks three public libraries of research: OpenAlex, Crossref and Semantic Scholar. They get a few of your search words. To check a source, they get its title, first author and year, or its DOI. They are not told who asks.',
        ],
      },
      {
        title: 'Every sign-in is recorded',
        body: [
          'Each time someone signs in, or tries to, we record the time, the email address that was typed, the internet address, the kind of browser and device, and whether it worked. The owner and the people who help run BRAINS can see this list. We use it to protect accounts, and delete each record after 12 months.',
        ],
      },
      {
        title: 'Cookies and your browser',
        body: [
          'One cookie remembers this device for 400 days, also after you sign out. It lets us recognise a device that was blocked. Another cookie keeps you signed in for up to 30 days.',
          'While you write, text that has not reached BRAINS yet is kept in your browser. Signing out deletes it.',
          'BRAINS has no advertising cookies.',
        ],
      },
      {
        title: 'When an account is removed',
        body: [
          'The account and its projects are hidden at once. After 30 days they are deleted, and cannot be brought back.',
        ],
      },
      {
        title: 'Questions',
        body: ['Sign in and choose “Field manual: get help” at the bottom of any page.'],
      },
    ],
  },
} as const;
