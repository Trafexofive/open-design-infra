// Freesewing ships ESM without .d.ts — declare the modules we use.
declare module "@freesewing/core" {
  export class Design {
    constructor(config: unknown);
    draft(): void;
    render(): string;
  }
}

declare module "@freesewing/brian" {
  import { Design } from "@freesewing/core";
  export const Brian: { new (config: { measurements: Record<string, number>; options?: Record<string, unknown> }): Design };
}
