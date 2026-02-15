const Tool = require('./Tool');

/**
 * Tool for making HTTP/HTTPS requests using fetch API.
 */
class HttpTool extends Tool {
  constructor() {
    super(
      'http_request',
      'Makes HTTP/HTTPS GET requests to retrieve data from URLs',
      {
        type: 'object',
        required: ['url'],
        properties: {
          url: { type: 'string' },
          method: { 
            type: 'string', 
            enum: ['GET', 'POST', 'PUT', 'DELETE'], 
            default: 'GET' 
          },
          headers: { type: 'object' },
          body: { type: 'string' }
        }
      }
    );
  }

  async execute(params) {
    const { url, method = 'GET', headers = {}, body } = params;
    
    const options = {
      method,
      headers
    };
    
    if (body && (method === 'POST' || method === 'PUT')) {
      options.body = body;
    }
    
    try {
      const response = await fetch(url, options);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      
      const contentType = response.headers.get('content-type');
      if (contentType && contentType.includes('application/json')) {
        return await response.json();
      } else {
        return await response.text();
      }
    } catch (error) {
      throw new Error(`Request failed: ${error.message}`);
    }
  }
}

module.exports = HttpTool;
