export const missions = {
  label: 'Mission',
  names: {
    proposal: 'First Strike',
    chapter_set: 'Groundwork',
    dissertation: 'Final Assault',
  },
  finish: ['Mission complete', 'This part is finished'],
  ready:
    'All checks clear. Every page check passed. If you have finished writing this part, call it finished.',
  careful: 'This is your own decision. It does not mean that your university accepted it.',
  missing: {
    being_made: 'You can finish this mission when the files are ready.',
    not_made: 'You can finish this mission after the files are made.',
    checks_failed: 'You can finish this mission when every page check passes.',
    text_changed: 'You changed the text after this export. Export it again to finish this mission.',
  },
  done: 'Mission complete',
  proof: (n: number) => (n === 1 ? '1 page check passed' : `${n} page checks passed`),
  finishedOn: 'Finished',
  nowRank: (rank: string) => `Your rank is now ${rank}.`,
  rank: ['Rank', 'From the parts of your research that you finished'],
  ranks: {
    recruit: 'Recruit',
    scout: 'Scout',
    operator: 'Operator',
    specialist: 'Specialist',
    squad_leader: 'Squad Leader',
    field_commander: 'Field Commander',
  },
  count: (n: number) => (n === 1 ? '1 finished mission' : `${n} finished missions`),
  next: (n: number, rank: string) =>
    n === 1 ? `Finish 1 more to become ${rank}.` : `Finish ${n} more to become ${rank}.`,
  private: 'Eyes only. Only you see this. It is never in a file that you export.',
} as const;
