const https = require('https');
const http = require('http');
const Tool = require('./Tool');

/**
 * Tool for making HTTP/HTTPS requests.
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
          url: { type: 'string' }
        }
      }
    );
  }

  async execute(params) {
    const { url } = params;
    
    return new Promise((resolve, reject) => {
      const protocol = url.startsWith('https') ? https : http;
      
      const request = protocol.get(url, (response) => {
        let data = '';
        
        response.on('data', (chunk) => {
          data += chunk;
        });
        
        response.on('end', () => {
          if (response.statusCode >= 200 && response.statusCode < 300) {
            resolve(data);
          } else {
            reject(new Error(`HTTP ${response.statusCode}: ${response.statusMessage}`));
          }
        });
      });
      
      request.on('error', (error) => {
        reject(new Error(`Request failed: ${error.message}`));
      });
      
      request.setTimeout(10000, () => {
        request.destroy();
        reject(new Error('Request timeout'));
      });
    });
  }
}

module.exports = HttpTool;
