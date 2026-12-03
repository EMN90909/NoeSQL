# NoeQL for VS Code

Syntax highlighting for `.nql` source files, native NoeQL language server, open-schema completion, diagnostics, definition, hover and formatting. Database directories remain `.noeql`; they are not query source files.

Build locally with `make package-vscode`, then install the resulting unsigned VSIX using VS Code's **Extensions: Install from VSIX**. Configure the machine-scoped `noeql.serverPath` to a trusted NoeSQL CLI executable; the extension launches `noesql lsp` without a shell. It does not access database credentials or open a database. Only trusted workspaces are supported. The native server is not bundled; install a qualified Noqeri SDK and NoeSQL separately. No marketplace publication or real VS Code host test is claimed. The editor bridge uses Node inside VS Code only; the engine and LSP are native Noqeri.
