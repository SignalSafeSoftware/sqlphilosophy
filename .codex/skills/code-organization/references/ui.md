# UI libraries and themes

Keep primitives independent of feature pages, routing and data loading. Compose controls into feature components and pages. Reuse a common form or layout when structure and semantics match. Keep focus, keyboard behavior, accessible names and error associations with the control or composition that implements them.

Keep tokens, foundations and component styles in the theme owner. Use semantic styling hooks for visual differences. Where widget behavior differs, prefer supported component props or slots. Introduce a narrow adapter only for a real incompatibility, such as a graph widget available in one framework. Define who mounts, updates and disposes it. Avoid a universal provider that wraps every button and input.

Check the shipped CSS entry points, asset paths, style order and declared side effects. Exercise relevant themes, interactions and responsive layouts when presentation changes.
