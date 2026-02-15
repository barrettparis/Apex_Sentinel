/**
 * Base class for all tools.
 * Tools should extend this class and implement the execute method.
 */
class Tool {
  /**
   * Create a new tool.
   * @param {string} name - The unique name of the tool
   * @param {string} description - A brief description of what the tool does
   */
  constructor(name, description) {
    if (this.constructor === Tool) {
      throw new Error("Tool is an abstract class and cannot be instantiated directly.");
    }
    this.name = name;
    this.description = description;
  }

  /**
   * Execute the tool with the given parameters.
   * @param {Object} params - Parameters for the tool execution
   * @returns {Promise<any>} The result of the tool execution
   */
  async execute(params) {
    throw new Error("Subclasses must implement the execute method.");
  }
}

module.exports = Tool;
