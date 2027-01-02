import { type Model, toModel, toText } from './form-model';
import type { FormText } from './forms';

const MOST_STEPS = 100;

/** What the desk needs of the saver. */
type Safe = {
  text: FormText;
  look: { turn: number };
  change: (text: FormText) => void;
  watch: (tell: () => void) => unknown;
};
export type DeskLook = { model: Model; canUndo: boolean; canRedo: boolean };

/** The form on the work bench. Every change goes to the saver, and can be taken back. */
export class Desk {
  look: DeskLook;
  private past: Model[] = [];
  private future: Model[] = [];
  private tag = '';
  private turn: number;
  private readonly watchers = new Set<() => void>();

  constructor(private readonly saver: Safe) {
    this.look = { model: toModel(saver.text), canUndo: false, canRedo: false };
    this.turn = saver.look.turn;
    saver.watch(() => {
      if (saver.look.turn === this.turn) return;
      // Another text took the place of this one, so the steps back lead nowhere any more.
      this.turn = saver.look.turn;
      [this.past, this.future, this.tag] = [[], [], ''];
      this.show(toModel(saver.text, this.look.model));
    });
  }

  readonly watch = (tell: () => void) => {
    this.watchers.add(tell);
    return () => this.watchers.delete(tell);
  };
  readonly now = () => this.look;

  private show(model: Model) {
    this.look = { model, canUndo: !!this.past.length, canRedo: !!this.future.length };
    for (const tell of this.watchers) tell();
  }

  /** Changes with the same tag, one after the other, are one step back: typing in one field. */
  readonly change = (edit: (model: Model) => Model, tag = '') => {
    const { model } = this.look;
    const next = edit(model);
    if (next === model) return;
    if (!tag || tag !== this.tag) this.past = [...this.past, model].slice(-MOST_STEPS);
    this.tag = tag;
    this.future = [];
    this.show(next);
    this.saver.change(toText(next));
  };

  readonly undo = () => this.step(this.past, this.future);
  readonly redo = () => this.step(this.future, this.past);
  private step(from: Model[], to: Model[]) {
    const model = from.pop();
    if (!model) return;
    to.push(this.look.model);
    this.tag = '';
    this.show(model);
    this.saver.change(toText(model));
  }
}
