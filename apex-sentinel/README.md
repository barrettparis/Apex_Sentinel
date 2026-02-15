# Apex Sentinel

Advanced monitoring and alerting system for critical infrastructure.

## Features

- Real-time system monitoring
- Customizable alert thresholds
- Multiple notification channels
- User authentication and authorization
- Responsive dashboard

## Getting Started

### Prerequisites

- Node.js (v16 or higher)
- MongoDB
- npm or yarn

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/your-username/apex-sentinel.git
   cd apex-sentinel
   ```

2. Install dependencies:
   ```bash
   npm install
   cd client && npm install
   ```

3. Set up environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. Start the development server:
   ```bash
   npm run dev
   ```

The application will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:5000

## Project Structure

- `server/` - Backend Express.js application
- `client/` - Frontend React application
- `models/` - Database models (to be added)
- `routes/` - API routes (to be added)
- `controllers/` - Business logic (to be added)

## License

MIT
