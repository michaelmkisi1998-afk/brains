import { useColorScheme } from 'react-native';

/** The tokens of docs/UI_UX.md, section 6. Night in the dark, and Daylight in the sun. */
const NIGHT = {
  ground: '#121819',
  panel: '#1C2526',
  line: '#718080',
  text: '#ECE8DB',
  soft: '#B3B9AC',
  main: '#E0AC4A',
  onMain: '#121819',
  good: '#8CC27A',
  bad: '#F08A78',
};
export type Look = typeof NIGHT;
const DAYLIGHT: Look = {
  ground: '#FFFFFF',
  panel: '#F2F0EA',
  line: '#4F5957',
  text: '#1A1F1E',
  soft: '#4F5957',
  main: '#7A5510',
  onMain: '#FFFFFF',
  good: '#2F6B2A',
  bad: '#A8321F',
};
export const useLook = (): Look => (useColorScheme() === 'dark' ? NIGHT : DAYLIGHT);

/** What a respondent sees. It never follows the theme. */
export const PLAIN = {
  ground: '#FFFFFF',
  text: '#1A1F1E',
  soft: '#4F5957',
  main: '#1F5F7C',
  chosen: '#E6F0F5',
  track: '#DDE3E4',
  bad: '#A8321F',
};
/** In every phone, so no font has to be carried along. */
export const LABEL = 'sans-serif-condensed';
export const TOUCH = 52;
