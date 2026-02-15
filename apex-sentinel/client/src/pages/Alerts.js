import React from 'react';
import { Container, Typography, Box } from '@mui/material';

const Alerts = () => {
  return (
    <Container maxWidth="lg">
      <Box sx={{ my: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Active Alerts
        </Typography>
        <Typography variant="body1">
          View and manage your system alerts here. Configure alert thresholds 
          and notification preferences in the Settings section.
        </Typography>
      </Box>
    </Container>
  );
};

export default Alerts;
