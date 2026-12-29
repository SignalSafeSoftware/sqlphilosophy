# sqlphilosophy · Code Quality review

[Return to the review backlog](backlog.md) · 18 December 2026 · [Scanned commit](https://github.com/SignalSafeSoftware/sqlphilosophy/commit/4f9268041fcf6f96adec530c4d350af3910a941f)

100 open GitHub findings across 10 rule and severity groups. The scan returned 24 errors, 3 warnings and 73 notes.

Each checkbox tracks one GitHub finding. The ID is the provider’s finding number. The source links are pinned to the scanned revision. Check the current code and record the decision, reviewer, date and verification link before checking a box. A diagnostic alone does not prove incorrect behavior. Keep a deferred item open with its reason and next review trigger.

## Review order

- [Error · py/undefined-export](#py-undefined-export) — 20
- [Error · py/side-effect-in-assert](#py-side-effect-in-assert) — 4
- [Warning · py/file-not-closed](#py-file-not-closed) — 2
- [Warning · py/unreachable-statement](#py-unreachable-statement) — 1
- [Note · py/ineffectual-statement](#py-ineffectual-statement) — 60
- [Note · py/unnecessary-lambda](#py-unnecessary-lambda) — 1
- [Note · py/unused-import](#py-unused-import) — 7
- [Note · py/unused-global-variable](#py-unused-global-variable) — 1
- [Note · py/import-and-import-from](#py-import-and-import-from) — 3
- [Note · py/unexpected-raise-in-special-method](#py-unexpected-raise-in-special-method) — 1

<a id="py-undefined-export"></a>

## Error · `py/undefined-export`

An export may fail at import time. Check runtime bindings, type-only imports, lazy attributes and generated symbols before changing the public API. Verify the named import and documented star-export behavior in a clean consumer.

- [ ] **CQ-142** · [`src/sqlphilosophy/types.py:17`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L17) — The name 'ApiObject' is exported by __all__ but is not defined.
- [ ] **CQ-143** · [`src/sqlphilosophy/types.py:18`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L18) — The name 'ApiScalar' is exported by __all__ but is not defined.
- [ ] **CQ-144** · [`src/sqlphilosophy/types.py:19`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L19) — The name 'IdList' is exported by __all__ but is not defined.
- [ ] **CQ-145** · [`src/sqlphilosophy/types.py:20`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L20) — The name 'JSONObject' is exported by __all__ but is not defined.
- [ ] **CQ-146** · [`src/sqlphilosophy/types.py:21`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L21) — The name 'JSONScalar' is exported by __all__ but is not defined.
- [ ] **CQ-12** · [`src/sqlphilosophy/types.py:22`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L22) — The name 'JSONValue' is exported by __all__ but is not defined.
- [ ] **CQ-147** · [`src/sqlphilosophy/types.py:23`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L23) — The name 'OrmModel' is exported by __all__ but is not defined.
- [ ] **CQ-14** · [`src/sqlphilosophy/types.py:24`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L24) — The name 'PrimaryKey' is exported by __all__ but is not defined.
- [ ] **CQ-15** · [`src/sqlphilosophy/types.py:25`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L25) — The name 'RowMapping' is exported by __all__ but is not defined.
- [ ] **CQ-148** · [`src/sqlphilosophy/types.py:26`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L26) — The name 'RowValue' is exported by __all__ but is not defined.
- [ ] **CQ-149** · [`src/sqlphilosophy/types.py:27`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L27) — The name 'SqlBindParams' is exported by __all__ but is not defined.
- [ ] **CQ-150** · [`src/sqlphilosophy/types.py:28`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L28) — The name 'SqlClause' is exported by __all__ but is not defined.
- [ ] **CQ-151** · [`src/sqlphilosophy/types.py:29`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L29) — The name 'SqlFilter' is exported by __all__ but is not defined.
- [ ] **CQ-152** · [`src/sqlphilosophy/types.py:30`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L30) — The name 'SqlFilters' is exported by __all__ but is not defined.
- [ ] **CQ-21** · [`src/sqlphilosophy/types.py:31`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L31) — The name 'SqlFromClause' is exported by __all__ but is not defined.
- [ ] **CQ-153** · [`src/sqlphilosophy/types.py:32`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L32) — The name 'SqlLateral' is exported by __all__ but is not defined.
- [ ] **CQ-154** · [`src/sqlphilosophy/types.py:33`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L33) — The name 'SqlOrderColumn' is exported by __all__ but is not defined.
- [ ] **CQ-155** · [`src/sqlphilosophy/types.py:34`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L34) — The name 'SqlScalarSubquery' is exported by __all__ but is not defined.
- [ ] **CQ-156** · [`src/sqlphilosophy/types.py:35`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L35) — The name 'SqlSelect' is exported by __all__ but is not defined.
- [ ] **CQ-157** · [`src/sqlphilosophy/types.py:36`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L36) — The name 'SqlTable' is exported by __all__ but is not defined.

<a id="py-side-effect-in-assert"></a>

## Error · `py/side-effect-in-assert`

Optimized Python can omit the entire assertion. Separate any required mutation or I/O from the predicate. Check both normal and optimized execution, including failure paths. Keep test assertions meaningful.

- [ ] **CQ-158** · [`tests/test_async_repository.py:120`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_async_repository.py#L120) — This 'assert' statement contains an expression which may have side effects.
- [ ] **CQ-223** · [`tests/test_composite_repository.py:61`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_composite_repository.py#L61) — This 'assert' statement contains an expression which may have side effects.
- [ ] **CQ-224** · [`tests/test_composite_repository.py:62`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_composite_repository.py#L62) — This 'assert' statement contains an expression which may have side effects.
- [ ] **CQ-159** · [`tests/test_sync_repository.py:108`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_sync_repository.py#L108) — This 'assert' statement contains an expression which may have side effects.

<a id="py-file-not-closed"></a>

## Warning · `py/file-not-closed`

Confirm who owns the stream. Ensure cleanup on normal and exceptional exits while preserving any ownership transfer. Verify that consumers can still read the data.

- [ ] **CQ-361** · [`.codex/skills/sonar-code-audit/scripts/verify_sonar.py:387`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/.codex/skills/sonar-code-audit/scripts/verify_sonar.py#L387) — File is opened but is not closed.
- [ ] **CQ-362** · [`.codex/skills/sonar-code-audit/scripts/verify_sonar.py:390`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/.codex/skills/sonar-code-audit/scripts/verify_sonar.py#L390) — File is opened but is not closed.

<a id="py-unreachable-statement"></a>

## Warning · `py/unreachable-statement`

Trace returns, exceptions and guard conditions. Determine whether the branch should execute or is obsolete. Verify both sides of the intended condition with behavior tests.

- [ ] **CQ-87** · [`tests/test_audit.py:35`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_audit.py#L35) — This statement is unreachable.

<a id="py-ineffectual-statement"></a>

## Note · `py/ineffectual-statement`

A bare expression may be accidental or intentionally trigger a property or descriptor. Check generated and example code as well as runtime side effects. Verify the intended observable result before removing anything.

- [ ] **CQ-348** · [`docs/examples/typed_repository_async.py:146`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_async.py#L146) — This statement has no effect.
- [ ] **CQ-349** · [`docs/examples/typed_repository_async.py:148`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_async.py#L148) — This statement has no effect.
- [ ] **CQ-350** · [`docs/examples/typed_repository_async.py:150`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_async.py#L150) — This statement has no effect.
- [ ] **CQ-379** · [`docs/examples/typed_repository_sync.py:160`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_sync.py#L160) — This statement has no effect.
- [ ] **CQ-380** · [`docs/examples/typed_repository_sync.py:162`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_sync.py#L162) — This statement has no effect.
- [ ] **CQ-381** · [`docs/examples/typed_repository_sync.py:164`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_sync.py#L164) — This statement has no effect.
- [ ] **CQ-294** · [`src/sqlphilosophy/aio/protocols.py:24`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L24) — This statement has no effect.
- [ ] **CQ-295** · [`src/sqlphilosophy/aio/protocols.py:28`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L28) — This statement has no effect.
- [ ] **CQ-296** · [`src/sqlphilosophy/aio/protocols.py:32`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L32) — This statement has no effect.
- [ ] **CQ-297** · [`src/sqlphilosophy/aio/protocols.py:50`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L50) — This statement has no effect.
- [ ] **CQ-298** · [`src/sqlphilosophy/aio/protocols.py:52`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L52) — This statement has no effect.
- [ ] **CQ-299** · [`src/sqlphilosophy/aio/protocols.py:54`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L54) — This statement has no effect.
- [ ] **CQ-300** · [`src/sqlphilosophy/aio/protocols.py:56`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L56) — This statement has no effect.
- [ ] **CQ-318** · [`src/sqlphilosophy/aio/protocols.py:58`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L58) — This statement has no effect.
- [ ] **CQ-319** · [`src/sqlphilosophy/aio/protocols.py:60`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L60) — This statement has no effect.
- [ ] **CQ-320** · [`src/sqlphilosophy/aio/protocols.py:62`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L62) — This statement has no effect.
- [ ] **CQ-321** · [`src/sqlphilosophy/aio/protocols.py:71`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L71) — This statement has no effect.
- [ ] **CQ-329** · [`src/sqlphilosophy/aio/protocols.py:79`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L79) — This statement has no effect.
- [ ] **CQ-330** · [`src/sqlphilosophy/aio/protocols.py:81`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L81) — This statement has no effect.
- [ ] **CQ-331** · [`src/sqlphilosophy/aio/protocols.py:83`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L83) — This statement has no effect.
- [ ] **CQ-332** · [`src/sqlphilosophy/aio/protocols.py:85`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L85) — This statement has no effect.
- [ ] **CQ-333** · [`src/sqlphilosophy/aio/protocols.py:87`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L87) — This statement has no effect.
- [ ] **CQ-334** · [`src/sqlphilosophy/aio/protocols.py:89`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L89) — This statement has no effect.
- [ ] **CQ-335** · [`src/sqlphilosophy/aio/protocols.py:91`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L91) — This statement has no effect.
- [ ] **CQ-336** · [`src/sqlphilosophy/aio/protocols.py:93`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L93) — This statement has no effect.
- [ ] **CQ-337** · [`src/sqlphilosophy/aio/protocols.py:95`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L95) — This statement has no effect.
- [ ] **CQ-338** · [`src/sqlphilosophy/aio/protocols.py:97`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L97) — This statement has no effect.
- [ ] **CQ-339** · [`src/sqlphilosophy/aio/protocols.py:99`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L99) — This statement has no effect.
- [ ] **CQ-340** · [`src/sqlphilosophy/aio/protocols.py:108`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L108) — This statement has no effect.
- [ ] **CQ-341** · [`src/sqlphilosophy/aio/protocols.py:116`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L116) — This statement has no effect.
- [ ] **CQ-301** · [`src/sqlphilosophy/sync/protocols.py:23`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L23) — This statement has no effect.
- [ ] **CQ-302** · [`src/sqlphilosophy/sync/protocols.py:27`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L27) — This statement has no effect.
- [ ] **CQ-303** · [`src/sqlphilosophy/sync/protocols.py:31`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L31) — This statement has no effect.
- [ ] **CQ-304** · [`src/sqlphilosophy/sync/protocols.py:49`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L49) — This statement has no effect.
- [ ] **CQ-305** · [`src/sqlphilosophy/sync/protocols.py:51`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L51) — This statement has no effect.
- [ ] **CQ-306** · [`src/sqlphilosophy/sync/protocols.py:53`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L53) — This statement has no effect.
- [ ] **CQ-307** · [`src/sqlphilosophy/sync/protocols.py:55`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L55) — This statement has no effect.
- [ ] **CQ-308** · [`src/sqlphilosophy/sync/protocols.py:57`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L57) — This statement has no effect.
- [ ] **CQ-309** · [`src/sqlphilosophy/sync/protocols.py:59`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L59) — This statement has no effect.
- [ ] **CQ-310** · [`src/sqlphilosophy/sync/protocols.py:61`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L61) — This statement has no effect.
- [ ] **CQ-311** · [`src/sqlphilosophy/sync/protocols.py:70`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L70) — This statement has no effect.
- [ ] **CQ-312** · [`src/sqlphilosophy/sync/protocols.py:78`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L78) — This statement has no effect.
- [ ] **CQ-313** · [`src/sqlphilosophy/sync/protocols.py:80`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L80) — This statement has no effect.
- [ ] **CQ-314** · [`src/sqlphilosophy/sync/protocols.py:82`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L82) — This statement has no effect.
- [ ] **CQ-315** · [`src/sqlphilosophy/sync/protocols.py:84`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L84) — This statement has no effect.
- [ ] **CQ-316** · [`src/sqlphilosophy/sync/protocols.py:86`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L86) — This statement has no effect.
- [ ] **CQ-317** · [`src/sqlphilosophy/sync/protocols.py:88`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L88) — This statement has no effect.
- [ ] **CQ-322** · [`src/sqlphilosophy/sync/protocols.py:90`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L90) — This statement has no effect.
- [ ] **CQ-323** · [`src/sqlphilosophy/sync/protocols.py:92`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L92) — This statement has no effect.
- [ ] **CQ-324** · [`src/sqlphilosophy/sync/protocols.py:94`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L94) — This statement has no effect.
- [ ] **CQ-325** · [`src/sqlphilosophy/sync/protocols.py:96`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L96) — This statement has no effect.
- [ ] **CQ-326** · [`src/sqlphilosophy/sync/protocols.py:98`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L98) — This statement has no effect.
- [ ] **CQ-327** · [`src/sqlphilosophy/sync/protocols.py:107`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L107) — This statement has no effect.
- [ ] **CQ-328** · [`src/sqlphilosophy/sync/protocols.py:115`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L115) — This statement has no effect.
- [ ] **CQ-283** · [`src/sqlphilosophy/sync/read_repository.py:47`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/read_repository.py#L47) — This statement has no effect.
- [ ] **CQ-284** · [`src/sqlphilosophy/sync/read_repository.py:49`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/read_repository.py#L49) — This statement has no effect.
- [ ] **CQ-285** · [`src/sqlphilosophy/sync/registry.py:24`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/registry.py#L24) — This statement has no effect.
- [ ] **CQ-286** · [`src/sqlphilosophy/sync/registry.py:30`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/registry.py#L30) — This statement has no effect.
- [ ] **CQ-287** · [`src/sqlphilosophy/sync/registry.py:43`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/registry.py#L43) — This statement has no effect.
- [ ] **CQ-288** · [`src/sqlphilosophy/sync/registry.py:47`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/registry.py#L47) — This statement has no effect.

<a id="py-unnecessary-lambda"></a>

## Note · `py/unnecessary-lambda`

Compare argument binding, closure timing and callable signatures. Replace a wrapper only if the direct callable preserves these properties. Exercise the callback through its consumer.

- [ ] **CQ-378** · [`docs/examples/typed_repository_sync.py:174`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/docs/examples/typed_repository_sync.py#L174) — This 'lambda' is just a simple wrapper around a callable object. Use that object directly.

<a id="py-unused-import"></a>

## Note · `py/unused-import`

Check registration side effects, type checking, re-exports and plugin discovery. Remove only a genuinely unused import. Verify public imports and application startup.

- [ ] **CQ-202** · [`src/sqlphilosophy/aio/protocols.py:11`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/protocols.py#L11) — Import of 'ServiceRepositoryProtocol' is not used.
- [ ] **CQ-205** · [`src/sqlphilosophy/aio/repository.py:8`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/aio/repository.py#L8) — Import of 'ServiceRepository' is not used.
- [ ] **CQ-221** · [`src/sqlphilosophy/sync/composite.py:5`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/composite.py#L5) — Import of 'ServiceRepository' is not used.
- [ ] **CQ-203** · [`src/sqlphilosophy/sync/protocols.py:11`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/protocols.py#L11) — Import of 'ServiceRepositoryProtocol' is not used.
- [ ] **CQ-289** · [`src/sqlphilosophy/sync/read_repository.py:6`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/read_repository.py#L6) — Import of 'ServiceRepository' is not used.
- [ ] **CQ-204** · [`src/sqlphilosophy/sync/repository.py:8`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/sync/repository.py#L8) — Import of 'ServiceRepository' is not used.
- [ ] **CQ-216** · [`src/sqlphilosophy/types.py:11`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/types.py#L11) — Import of 'CursorResult' is not used.

<a id="py-unused-global-variable"></a>

## Note · `py/unused-global-variable`

Check configuration loading, dynamic lookup and test references before retiring a module binding. Verify import behavior and any public contract.

- [ ] **CQ-31** · [`src/sqlphilosophy/audit/listener.py:84`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/src/sqlphilosophy/audit/listener.py#L84) — The global variable '_ATTACHED' is not used.

<a id="py-import-and-import-from"></a>

## Note · `py/import-and-import-from`

Check whether both module and direct imports are required for patching, typing or namespace ownership. Consolidate only when equivalent. Run relevant imports and mocks.

- [ ] **CQ-137** · [`tests/test_import_contract.py:5`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_import_contract.py#L5) — Module 'importlib' is imported with both 'import' and 'import from'.
- [ ] **CQ-138** · [`tests/test_import_contract.py:110`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_import_contract.py#L110) — Module 'sqlphilosophy.audit' is imported with both 'import' and 'import from'.
- [ ] **CQ-139** · [`tests/test_trusted_sql.py:5`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_trusted_sql.py#L5) — Module 'sqlphilosophy.trusted_sql' is imported with both 'import' and 'import from'.

<a id="py-unexpected-raise-in-special-method"></a>

## Note · `py/unexpected-raise-in-special-method`

Review the special method contract and paths that invoke it implicitly. Verify exceptional inputs and cleanup without masking the original exception.

- [ ] **CQ-217** · [`tests/test_strict_row_decoders.py:122`](https://github.com/SignalSafeSoftware/sqlphilosophy/blob/4f9268041fcf6f96adec530c4d350af3910a941f/tests/test_strict_row_decoders.py#L122) — This method always raises AssertionError - should raise an AttributeError instead.
