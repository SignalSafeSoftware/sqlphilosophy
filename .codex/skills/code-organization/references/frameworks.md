# React and Angular

## React

Place a hook beside the feature that owns its state or lifecycle. A photo selection hook can belong to photos even when the editor shell calls it. Trace who controls selection and who consumes its types. Keep pure parsing and formatting independent of React. Extract a single-use hook when it isolates meaningful behavior, and avoid wrappers that merely rename another hook.

For an email editor, keep fields, folder selection and email transformations together. Let the editor shell coordinate sections and injected previews. Promote generic collection selection only after verifying that the selection rules match across features.

## Angular

Group a feature's route components, templates, styles, directives, pipes and services together. Preserve standalone imports or module declarations, provider scope and lazy route boundaries. A service owning a single editor session should not become a global singleton through a file move.

## Shared behavior

Keep framework lifecycle, rendering and injection in the respective implementation. Extract a framework-neutral contract or operation when the same rule has real consumers. Share wire formats and domain logic without importing React into Angular or introducing framework types in a portable core.
