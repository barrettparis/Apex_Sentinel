/**
 * Base class for all tools.
 * Tools should extend this class and implement the execute method.
 */
class Tool {
  /**
   * Create a new tool.
   * @param {string} name - The unique name of the tool
   * @param {string} description - A brief description of what the tool does
   * @param {Object} [inputSchema] - JSON schema for input validation (optional)
   */
  constructor(name, description, inputSchema = null) {
    if (this.constructor === Tool) {
      throw new Error("Tool is an abstract class and cannot be instantiated directly.");
    }
    this.name = name;
    this.description = description;
    this.inputSchema = inputSchema;
  }

  /**
   * Validate input parameters against the input schema (if provided).
   * @param {Object} params - Parameters to validate
   * @throws {Error} If validation fails
   */
  validateInput(params) {
    if (!this.inputSchema) {
      return;
    }

    // Simple validation for required properties
    if (this.inputSchema.required) {
      for (const requiredField of this.inputSchema.required) {
        if (!(requiredField in params)) {
          throw new Error(`Missing required parameter: ${requiredField}`);
        }
      }
    }

    // Type validation for properties
    if (this.inputSchema.properties) {
      for (const [key, propSchema] of Object.entries(this.inputSchema.properties)) {
        if (params.hasOwnProperty(key)) {
          const value = params[key];
          const expectedType = propSchema.type;
          
          if (expectedType === 'string' && typeof value !== 'string') {
            throw new Error(`Parameter "${key}" must be a string`);
          } else if (expectedType === 'number' && typeof value !== 'number') {
            throw new Error(`Parameter "${key}" must be a number`);
          } else if (expectedType === 'boolean' && typeof value !== 'boolean') {
            throw new Error(`Parameter "${key}" must be a boolean`);
          } else if (expectedType === 'array' && !Array.isArray(value)) {
            throw new Error(`Parameter "${key}" must be an array`);
          } else if (expectedType === 'object' && (typeof value !== 'object' || value === null || Array.isArray(value))) {
            throw new Error(`Parameter "${key}" must be an object`);
          }
        }
      }
    }
  }

  /**
   * Execute the tool with the given parameters.
   * @param {Object} params - Parameters for the tool execution
   * @returns {Promise<any>} The result of the tool execution
   */
  async execute(params) {
    this.validateInput(params);
    throw new Error("Subclasses must implement the execute method.");
  }
}

module.exports = Tool;
