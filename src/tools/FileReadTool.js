const fs = require('fs').promises;
const Tool = require('./Tool');

/**
 * Tool for reading file contents.
 */
class FileReadTool extends Tool {
  constructor() {
    super(
      'read_file',
      'Reads the contents of a file from the filesystem',
      {
        type: 'object',
        required: ['path'],
        properties: {
          path: { type: 'string' }
        }
      }
    );
  }

  async execute(params) {
    const { path } = params;
    try {
      const content = await fs.readFile(path, 'utf8');
      return content;
    } catch (error) {
      throw new Error(`Failed to read file "${path}": ${error.message}`);
    }
  }
}

module.exports = FileReadTool;
