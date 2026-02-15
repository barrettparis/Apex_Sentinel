import React from 'react';
import { Container, Typography, Box } from '@mui/material';

const Settings = () => {
  return (
    <Container maxWidth="lg">
      <Box sx={{ my: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          System Settings
        </Typography>
        <Typography variant="body1">
          Configure your Apex Sentinel monitoring preferences, notification 
          channels, and integration settings.
        </Typography>
      </Box>
    </Container>
  );
};

export default Settings;
