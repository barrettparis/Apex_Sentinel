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
          path: { type: 'string' },
          encoding: { 
            type: 'string', 
            enum: ['utf8', 'base64', 'hex', 'binary'], 
            default: 'utf8' 
          }
        }
      }
    );
  }

  async execute(params) {
    const { path, encoding = 'utf8' } = params;
    try {
      const content = await fs.readFile(path, { encoding });
      return content;
    } catch (error) {
      throw new Error(`Failed to read file "${path}": ${error.message}`);
    }
  }
}

module.exports = FileReadTool;
