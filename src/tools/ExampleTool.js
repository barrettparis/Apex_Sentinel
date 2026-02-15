const Tool = require('./Tool');

/**
 * Example implementation of a tool that adds two numbers.
 */
class ExampleTool extends Tool {
  constructor() {
    super('add', 'Adds two numbers together');
  }

  async execute(params) {
    const { a, b } = params;
    
    if (typeof a !== 'number' || typeof b !== 'number') {
      throw new Error('Both parameters "a" and "b" must be numbers');
    }
    
    return a + b;
  }
}

module.exports = ExampleTool;
