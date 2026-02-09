import * as path from 'path';
import { workspace, ExtensionContext, window } from 'vscode';
import {
    LanguageClient,
    LanguageClientOptions,
    ServerOptions,
    Executable
} from 'vscode-languageclient/node';

let client: LanguageClient;

export function activate(context: ExtensionContext) {
    // Run the LSP server module directly using uv (src layout)
    const command = 'uv';
    const args = ['run', 'python', '-m', 'src.ponkey_lsp.server'];
    
    // Use the extension's directory as cwd (where pyproject.toml and src/ live)
    // NOT the user's workspace folder
    const cwd = context.extensionPath;

    function makeShellExecutable(workDir: string) {
        if (process.platform === 'win32') {
            // Use cmd to change directory and run the command on Windows
            return { command: 'cmd', args: ['/c', `cd /d "${workDir}" && ${command} ${args.join(' ')}`], options: { cwd: workDir } };
        }

        // Use bash for POSIX systems
        return { command: 'bash', args: ['-lc', `cd "${workDir}" && ${command} ${args.join(' ')}`], options: { cwd: workDir } };
    }

    const serverOptions: ServerOptions = {
        run: makeShellExecutable(cwd),
        debug: makeShellExecutable(cwd)
    };

    // Options to control the language client
    const clientOptions: LanguageClientOptions = {
        // Register the server for plain text documents
        documentSelector: [
            { scheme: 'file', language: 'ponkey' },
            { scheme: 'file', language: 'jqe' }
        ],
        synchronize: {
            // Notify the server about file changes to '.clientrc files contained in the workspace
            fileEvents: workspace.createFileSystemWatcher('**/.clientrc')
        }
    };

    // Create the language client and start the client.
    client = new LanguageClient(
        'ponkeyLsp',
        'Ponkey LSP',
        serverOptions,
        clientOptions
    );

    const output = window.createOutputChannel('Ponkey LSP');
    output.appendLine(`Starting Ponkey LSP server with: ${command} ${args.join(' ')} (cwd=${cwd})`);
    output.show(true);

    // Start the client. This will also launch the server
    client.start().then(() => {
        output.appendLine('Ponkey LSP client ready');
    }).catch((err) => {
        output.appendLine('Ponkey LSP client failed to initialize: ' + String(err));
        window.showErrorMessage('Ponkey LSP failed to initialize. See output for details.');
    });
}

export function deactivate(): Thenable<void> | undefined {
    if (!client) {
        return undefined;
    }
    return client.stop().catch(() => undefined);
}
