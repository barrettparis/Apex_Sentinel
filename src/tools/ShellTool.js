const { exec } = require('child_process');
const Tool = require('./Tool');

/**
 * Tool for executing shell commands.
 */
class ShellTool extends Tool {
  constructor() {
    super(
      'execute_shell',
      'Executes shell commands and returns the output',
      {
        type: 'object',
        required: ['command'],
        properties: {
          command: { type: 'string' },
          timeout: { type: 'number', default: 30000 }
        }
      }
    );
  }

  async execute(params) {
    const { command, timeout = 30000 } = params;
    
    return new Promise((resolve, reject) => {
      const process = exec(command, { timeout }, (error, stdout, stderr) => {
        if (error) {
          reject(new Error(`Command failed: ${error.message}\nstderr: ${stderr}`));
        } else {
          resolve(stdout);
        }
      });
    });
  }
}

module.exports = ShellTool;
