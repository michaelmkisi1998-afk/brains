import type { TooMuch } from './keep/record';
import type { StopReason } from './keep/vault';

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
/** The military word, and beside it what it means. */
export type Pair = readonly [string, string];
type Notice = { title: string; body: string };

/** For the operator. The words that a respondent sees are further down. */
export const words = {
  opening: ['Stand by', 'Opening'] as Pair,
  base: ['Field base', 'Phone home'] as Pair,
  brief: {
    title: 'Mission brief',
    plain: 'Read this before you collect',
    body: [
      'You can collect with no connection. Every answer is saved on this phone as you give it, and encrypted.',
      'Until you sync, this phone holds the only copy. If you remove the app, clear its data, reset the phone or lose it, those records are gone. Nobody can bring them back.',
      'So connect and sync every day.',
    ],
    go: ['Understood', 'I will sync every day'] as Pair,
  },
  reminder: {
    title: (n: number) =>
      n === 1 ? '1 record is not safe at base yet' : `${n} records are not safe at base yet`,
    body: 'What is only on this phone is lost if the phone is lost or the app is removed. Connect and sync.',
    seen: ['Understood', 'Show this tomorrow'] as Pair,
  },
  join: {
    title: ['Report for duty', 'Join a study'] as Pair,
    help: 'Type the code that the researcher gave you. You need a connection for this.',
    code: 'Code',
    example: 'Such as ABCDE-23456',
    go: ['Report', 'Join with this code'] as Pair,
    busy: ['Stand by', 'Asking'] as Pair,
    back: 'Back',
    empty: 'Type the code first.',
    unfinished: 'You asked with this code before, and no answer came. It is safe to ask again.',
  },
  home: {
    operator: (name: string) => `Operator ${name}`,
    addStudy: ['New assignment', 'Join another study'] as Pair,
    never: 'Not synced yet',
    synced: (when: string) => `Last sync ${when}`,
    states: {
      here: ['On this phone', 'Not sent yet'] as Pair,
      sending: ['Sending', 'Record sent, files under way'] as Pair,
      safe: ['Safe at base', 'Sent and saved'] as Pair,
      attention: ['Needs attention', 'Look at these'] as Pair,
    },
    sync: ['Sync', 'Send now'] as Pair,
    syncing: ['Stand by', 'Sending'] as Pair,
    nothingToSend: ['Sync', 'Look for new forms'] as Pair,
    noForms: 'No orders yet. When the researcher gives you a form, sync to fetch it.',
    start: ['Start', 'New record'] as Pair,
    startOf: (title: string) => `Start a new record of ${title}`,
    notReady: 'Sync to fetch this form.',
    closed: 'Closed. No new records.',
    done: (n: number, target: number | null) =>
      target === null ? `${n} done from this phone` : `${n} of ${target} done from this phone`,
    drafts: ['Drafts', 'Started, not finished'] as Pair,
    draft: (title: string, when: string) => `${title}, started ${when}`,
    goOn: ['Resume', 'Go on'] as Pair,
    discard: ['Destroy', 'Delete forever'] as Pair,
    keep: 'Keep it',
    discardDraft: {
      title: 'Delete these answers forever?',
      body: 'This interview is not finished, and this phone holds the only copy. Nobody can bring it back.',
    } as Notice,
    look: ['Look', 'See what is wrong'] as Pair,
  },
  sync: {
    offline: {
      title: 'Comms down',
      body: 'No connection, or it broke off. What was not sent is still safe on this phone. Sync again when you are online.',
    } as Notice,
    safe: {
      title: 'All records safe at base',
      body: 'Nothing is waiting on this phone.',
    } as Notice,
    checking: {
      title: 'Holding position',
      body: 'The base is checking your files. Each record stays on this phone until that is done.',
    } as Notice,
    wait: (when: string): Notice => ({
      title: 'Holding position',
      body: `The base asked this phone to wait. The rest can go after ${when}. It is safe on this phone.`,
    }),
    clock: (minutes: number): Notice => ({
      title: 'Check the clock',
      body: `The clock of this phone is ${
        Math.abs(minutes) < 120
          ? count(Math.abs(minutes), 'minute')
          : count(Math.round(Math.abs(minutes) / 60), 'hour')
      } ${minutes < 0 ? 'behind' : 'ahead'}. Your records carry its time. Put it right in the phone's settings before you go on.`,
    }),
    failed: {
      title: 'Sync broke off',
      body: 'Something went wrong on this phone. Your records are still here. Close the app, open it and sync again.',
    } as Notice,
  },
  /** By the type that the server gives. For any other type, the server's own words are shown. */
  trouble: {
    banned: {
      title: 'Access locked',
      body: 'BRAINS has locked this account. The records on this phone are safe, and can be sent when the lock is lifted. Do not remove the app.',
    },
    paused: {
      title: 'Study on hold',
      body: 'This study is paused. The records on this phone are safe, and can be sent later. Do not remove the app. Ask the researcher.',
    },
    too_late: {
      title: 'Window closed',
      body: 'This phone was stopped more than 14 days ago, so its records cannot be sent. They are still here. Do not remove the app. Ask the researcher to bring you back.',
    },
    signed_out: {
      title: 'Clearance expired',
      body: 'This phone has to join the study again. The records on it are safe. Ask the researcher for a new code, and join with it on this phone.',
    },
    unknown: {
      title: 'Message not understood',
      body: 'The base gave an answer that this app does not know. Your records are safe on this phone. Update the app, or try again later.',
    },
  } as Record<string, Notice>,
  stopped: {
    title: 'Stood down',
    body: 'The researcher has stopped this phone. No new records can begin. You can still finish your drafts, and send what is here within 14 days.',
  } as Notice,
  maintenance: 'Base closed for a short time',
  attention: {
    title: ['Needs attention', 'Records that wait for you'] as Pair,
    back: 'Back',
    none: ['All clear', 'Nothing needs you'] as Pair,
    finished: (title: string, when: string) => `${title}, finished ${when}`,
    reasons: {
      damaged: 'The base says that this record is damaged, so it was not saved.',
      too_large: 'This record is too large for the base, so it was not saved.',
      unknown_form:
        'The base does not know this form for you, so the record was not saved. Ask the researcher to give you the form again, then try again.',
      id_taken:
        'The base already has another record with the same number, so this one was not saved.',
      refused: 'The base refused this record, so it was not saved.',
      file_refused:
        'The answers are at base. A photo, sound or file of this record was refused, so this phone holds its only copy.',
      file_stuck:
        'The answers are at base. A photo, sound or file of this record cannot be read or sent from this phone.',
      file_gone:
        'The answers are at base. A photo, sound or file that they name is no longer on this phone, so it cannot be sent. Tell the researcher.',
      files_not_asked:
        'The answers are at base. The base does not ask for the photos, sounds or files of this record, so this phone holds their only copy.',
    } as Record<string, string>,
    again: ['Go again', 'Try again'] as Pair,
    destroy: ['Destroy', 'Delete forever'] as Pair,
    warning: {
      whole: {
        title: 'Delete this record forever?',
        body: 'It was never saved at base. This phone holds the only copy, and nobody can bring it back. Talk to the researcher first.',
      },
      files: {
        title: 'Delete the files of this record forever?',
        body: 'The answers are at base, but not every photo, sound or file is. This phone holds the only copy, and nobody can bring it back. Talk to the researcher first.',
      },
    },
  },
  failed: {
    title: 'That did not work',
    body: 'Nothing was deleted. Try again. If it happens again, close the app and open it.',
  } as Notice,
  stops: {
    no_cipher: {
      title: 'Collection stopped',
      body: 'This app was built without encryption, so it will not collect anything. Install the right BRAINS app.',
    },
    key_gone: {
      title: 'The key is gone',
      body: 'This phone still holds the BRAINS database, but the key that opens it is gone. Records that were not sent cannot be read. The app has not deleted or replaced anything. Tell the researcher before you do anything else.',
    },
    database_gone: {
      title: 'The database is gone',
      body: 'This phone has been used with BRAINS, but the database that held its records is missing or empty. The app has not deleted or replaced anything. Tell the researcher before you do anything else.',
    },
    cannot_open: {
      title: 'The database does not open',
      body: 'The app has not deleted or replaced anything. Restart the phone and open the app again. If it still does not open, tell the researcher. Do not remove the app.',
    },
    safe_shut: {
      title: 'The key cannot be read',
      body: 'The safe of this phone did not answer. The app has not deleted or replaced anything. Restart the phone and open the app again. Do not remove the app.',
    },
  } satisfies Record<StopReason, Notice>,
};

/**
 * What a respondent may see on the phone, beside web/words/respondent.ts. Plain and calm. A Swahili
 * speaker must still check the Swahili before the first real use.
 */
const en = {
  finish: 'Finish',
  leave: 'Stop here for now',
  working: 'One moment.',
  lost: 'What was added here is no longer on this phone. Please add it again, or clear your answer.',
  notSaved: 'The last answer could not be saved. The phone may be full. Please stop here.',
  day: 'Day',
  month: 'Month',
  year: 'Year',
  hour: 'Hour',
  minute: 'Minute',
  take: 'Take the photo',
  again: 'Take it again',
  use: 'Use this photo',
  cancel: 'Cancel',
  startSound: 'Start recording',
  stopSound: 'Stop and keep it',
  recording: 'Recording now.',
  original: 'Added. The file itself also stays where it was on this phone.',
  problems: {
    permission: 'This phone does not allow it. You can change that in the settings of the phone.',
    place: 'The place was not found. Please try again outside.',
    clean:
      'This file cannot be used. Please choose a JPEG, PNG or WebP picture, or an M4A, MP3 or WAV sound.',
    large: 'This file is too large.',
    other: 'That did not work. Please try again.',
  },
  full: {
    group_rows: 'No more can be added here.',
    group_answers: 'No more can be added to this form.',
    record_files: 'No more photos, sounds or files can be added to this form.',
    record_bytes: 'This form is full. Please write less.',
  } satisfies Record<TooMuch, string>,
};

const sw: typeof en = {
  finish: 'Maliza',
  leave: 'Simama hapa kwa sasa',
  working: 'Subiri kidogo.',
  lost: 'Kilichoongezwa hapa hakipo tena kwenye simu hii. Tafadhali kiongeze tena, au futa jibu lako.',
  notSaved: 'Jibu la mwisho halikuhifadhiwa. Huenda simu imejaa. Tafadhali simama hapa.',
  day: 'Siku',
  month: 'Mwezi',
  year: 'Mwaka',
  hour: 'Saa',
  minute: 'Dakika',
  take: 'Piga picha',
  again: 'Piga tena',
  use: 'Tumia picha hii',
  cancel: 'Ghairi',
  startSound: 'Anza kurekodi',
  stopSound: 'Simamisha na uhifadhi',
  recording: 'Inarekodi sasa.',
  original: 'Imeongezwa. Faili lenyewe pia linabaki mahali lilipokuwa kwenye simu hii.',
  problems: {
    permission: 'Simu hii hairuhusu. Unaweza kubadilisha hilo kwenye mipangilio ya simu.',
    place: 'Mahali hapajapatikana. Tafadhali jaribu tena ukiwa nje.',
    clean:
      'Faili hili haliwezi kutumika. Tafadhali chagua picha ya JPEG, PNG au WebP, au sauti ya M4A, MP3 au WAV.',
    large: 'Faili hili ni kubwa mno.',
    other: 'Haikufanikiwa. Tafadhali jaribu tena.',
  },
  full: {
    group_rows: 'Huwezi kuongeza zaidi hapa.',
    group_answers: 'Huwezi kuongeza zaidi kwenye fomu hii.',
    record_files: 'Huwezi kuongeza picha, sauti au faili zaidi kwenye fomu hii.',
    record_bytes: 'Fomu hii imejaa. Tafadhali punguza maneno.',
  },
};

export type PhoneWords = typeof en;
const languages: Record<string, PhoneWords> = { en, sw };
export const phoneWords = (language: string): PhoneWords => languages[language] ?? en;

/** The name of each language, in that language. */
export const LANGUAGES: Record<string, string> = { en: 'English', sw: 'Kiswahili' };
