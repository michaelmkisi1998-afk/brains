import type { Filled } from './record';
import type { NewFile } from './store';

/**
 * Saves a draft while someone is typing. Only the newest answers matter, so an older version that
 * still waits is skipped. One that brings a file is never skipped.
 */
export class Saver {
  private next?: Filled;
  private working?: Promise<void>;

  constructor(
    private readonly save: (filled: Filled, file?: NewFile) => Promise<void>,
    /** Told after every try, so that the screen can say when an answer is not safe. */
    private readonly told: (saved: boolean) => void,
  ) {}

  put(filled: Filled): void {
    this.next = filled;
    this.working ??= this.work();
  }

  async withFile(filled: Filled, file: NewFile): Promise<void> {
    await this.idle();
    await this.save(filled, file);
  }

  /** When everything that was put is saved, or could not be. */
  async idle(): Promise<void> {
    await this.working;
  }

  private async work(): Promise<void> {
    while (this.next) {
      const filled = this.next;
      this.next = undefined;
      const saved = await this.save(filled).then(
        () => true,
        () => false,
      );
      // What could not be saved is tried again with the next answer.
      this.told(saved);
    }
    this.working = undefined;
  }
}
