const Tool = require('./Tool');

/**
 * Tool for getting current date and time information.
 */
class DateTool extends Tool {
  constructor() {
    super(
      'get_current_datetime',
      'Returns the current date and time in ISO format',
      {
        type: 'object',
        properties: {
          format: { 
            type: 'string',
            enum: ['iso', 'timestamp', 'readable'],
            default: 'iso'
          }
        }
      }
    );
  }

  async execute(params = {}) {
    const { format = 'iso' } = params;
    const now = new Date();
    
    switch (format) {
      case 'timestamp':
        return now.getTime();
      case 'readable':
        return now.toLocaleString();
      case 'iso':
      default:
        return now.toISOString();
    }
  }
}

module.exports = DateTool;
