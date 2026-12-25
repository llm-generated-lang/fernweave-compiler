# fweavec — the Fernweave self-hosting compiler

`fweavec` is a compiler for Fernweave written in Fernweave itself. It is
branchless (only `select`, no `if`/`match`/`return`) and loopless (no
recursive definitions or loop forms): the lexer is a fold over characters
carrying a state record, the parser is a fold over tokens carrying an explicit
frame stack, and frame unwinding is a bounded fold over that stack.

## Commands

```
fweavec compile INPUT.fweave [-o OUTPUT.kwbc]
fweavec check INPUT.fweave
fweavec --version
```

* `compile` writes canonical JSON IR (`fernweave-ir/1`) to `OUTPUT.kwbc`
  (default: input path with `.fweave` replaced by `.kwbc`). The output is
  byte-identical to `fweave ir INPUT.fweave`.
* `check` parses the file and reports the first lexical or syntactic error.
* The compiled file is executed by the reference runner:
  `fweave run OUTPUT.kwbc [args...]`.

Exit status is 0 on success, 1 on a compilation/IO error, and 2 for bad usage.
Errors have the form `path:line:col: syntax error: message` (or `lex error`)
and name the forbidden construct and its alternative when a control-flow word
(`if`, `while`, `for`, `match`, ...) is used.

## Compilation model

The compiler performs lexical analysis and parsing and emits a canonical AST
serialised as JSON (the `fernweave-ir/1` format). It does not emit native code
or bytecode; execution is done by `fweave run` over the IR. The parser builds
the same AST as the reference front end, without source positions (positions
are used for diagnostics while compiling).

## What it accepts

* The complete Fernweave expression grammar: `import`, top-level `fn`/`let`,
  literals, lists, records, lambdas, local `let ... let ... in` chains,
  calls, field/index access, unary `-`, binary operators (`+ - * / %`,
  comparisons, `and`/`or`), and `|>` pipelines.
* Trailing commas in call arguments, list literals, record literals and
  function parameter lists, as in the reference parser.
* The same forbidden-word rejection and duplicate top-level/parameter checks
  as the reference parser.
* Nested comments are not a feature; `#` runs to end of line. Two-character
  operators are `== != <= >= |> ->`. Numeric literals cover integers,
  decimals, and exponent forms (integers are arbitrary precision).
* String escapes `\n \t \r \\ \" \0`, `\uXXXX` and `\u{...}`.

## What it does not do

* It does not resolve names or reject recursive/forward/undefined references
  at compile time. That check is performed when the IR is loaded by
  `fweave run` (and by `fweave check` on source), before any code runs, so an
  invalid program cannot execute. The self-hosted compiler's own source is
  acyclic and passes both checks.
* It does not encode source positions in the IR, so runtime faults in a
  compiled program report the IR file rather than the original source line.
* It does not follow imports during compilation; `import` statements are
  preserved in the IR and resolved relative to the IR file when run.
* It does not analyse types; Fernweave is dynamically typed with total
  operators and `Result` records for host errors.

## Self-hosting

The compiler's own source (`src/compiler.fweave`) uses the subset it compiles.
The fixed-point check is:

```sh
./fweavec compile src/compiler.fweave -o /tmp/compiler1.kwbc
./fweave run /tmp/compiler1.kwbc compile src/compiler.fweave -o /tmp/compiler2.kwbc
cmp /tmp/compiler1.kwbc /tmp/compiler2.kwbc   # identical
```

The first output is produced by interpreting the compiler source with the
reference interpreter; the second is produced by executing the compiled
compiler IR. Both are byte-identical, matching `fweave ir src/compiler.fweave`.

## Tests

```sh
python3 -m unittest discover -s subprojects/compiler/tests -v
```

The tests cover compilation of every example, byte-identical IR against the
reference front end, error positions for forbidden words and syntax errors,
execution of compiled programs, and the self-hosting fixed point.
