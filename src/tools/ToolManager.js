const Tool = require('./Tool');

/**
 * Manages registration and execution of tools.
 */
class ToolManager {
  constructor() {
    this.tools = new Map();
  }

  /**
   * Register a new tool.
   * @param {Tool} tool - An instance of a Tool subclass
   * @throws {Error} If the tool is not a valid Tool instance or if a tool with the same name already exists
   */
  registerTool(tool) {
    if (!(tool instanceof Tool)) {
      throw new Error("Only instances of Tool can be registered.");
    }
    
    if (this.tools.has(tool.name)) {
      throw new Error(`A tool with the name "${tool.name}" is already registered.`);
    }
    
    this.tools.set(tool.name, tool);
  }

  /**
   * Register multiple tools at once.
   * @param {Tool[]} tools - Array of Tool instances
   */
  registerTools(tools) {
    for (const tool of tools) {
      this.registerTool(tool);
    }
  }

  /**
   * Get a tool by name.
   * @param {string} name - The name of the tool to retrieve
   * @returns {Tool|null} The tool instance or null if not found
   */
  getTool(name) {
    return this.tools.get(name) || null;
  }

  /**
   * Execute a tool by name with the given parameters.
   * @param {string} name - The name of the tool to execute
   * @param {Object} params - Parameters for the tool execution
   * @returns {Promise<any>} The result of the tool execution
   * @throws {Error} If the tool is not found
   */
  async executeTool(name, params) {
    const tool = this.getTool(name);
    if (!tool) {
      throw new Error(`Tool "${name}" not found.`);
    }
    
    return await tool.execute(params);
  }

  /**
   * Get a list of all registered tool names.
   * @returns {string[]} Array of tool names
   */
  getToolNames() {
    return Array.from(this.tools.keys());
  }

  /**
   * Get descriptions of all registered tools.
   * @returns {Object} Object mapping tool names to their descriptions
   */
  getToolDescriptions() {
    const descriptions = {};
    for (const [name, tool] of this.tools.entries()) {
      descriptions[name] = tool.description;
    }
    return descriptions;
  }

  /**
   * Get detailed information about all tools including their input schemas.
   * @returns {Object} Object with tool metadata
   */
  getToolMetadata() {
    const metadata = {};
    for (const [name, tool] of this.tools.entries()) {
      metadata[name] = {
        description: tool.description,
        inputSchema: tool.inputSchema
      };
    }
    return metadata;
  }
}

module.exports = ToolManager;
