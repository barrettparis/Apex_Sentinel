const Tool = require('./Tool');

/**
 * A practical calculator tool that can perform basic arithmetic operations.
 */
class CalculatorTool extends Tool {
  constructor() {
    super(
      'calculator',
      'Performs basic arithmetic operations: add, subtract, multiply, divide, power, sqrt',
      {
        type: 'object',
        required: ['operation'],
        properties: {
          operation: {
            type: 'string',
            enum: ['add', 'subtract', 'multiply', 'divide', 'power', 'sqrt']
          },
          a: { type: 'number' },
          b: { type: 'number' }
        }
      }
    );
  }

  async execute(params) {
    const { operation, a, b } = params;
    
    switch (operation) {
      case 'add':
        return a + b;
      case 'subtract':
        return a - b;
      case 'multiply':
        return a * b;
      case 'divide':
        if (b === 0) {
          throw new Error('Division by zero is not allowed');
        }
        return a / b;
      case 'power':
        return Math.pow(a, b);
      case 'sqrt':
        if (a < 0) {
          throw new Error('Cannot calculate square root of negative number');
        }
        return Math.sqrt(a);
      default:
        throw new Error(`Unsupported operation: ${operation}`);
    }
  }
}

module.exports = CalculatorTool;
