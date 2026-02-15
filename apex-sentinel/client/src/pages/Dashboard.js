import React from 'react';
import { Container, Typography, Box } from '@mui/material';

const Dashboard = () => {
  return (
    <Container maxWidth="lg">
      <Box sx={{ my: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Apex Sentinel Dashboard
        </Typography>
        <Typography variant="body1">
          Welcome to your monitoring dashboard. Here you can view system health, 
          active alerts, and performance metrics.
        </Typography>
      </Box>
    </Container>
  );
};

export default Dashboard;
