# Stage 1: Build the React application
FROM node:20-alpine AS builder

WORKDIR /app

# Copy package.json and package-lock.json (if available) for caching layers
COPY package.json package-lock.json* ./
RUN npm install

# Accept VITE_API_BASE_URL as a build argument
ARG VITE_API_BASE_URL
# Export it as an environment variable so Vite uses it during build
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

# Copy the rest of the frontend source
COPY . .

# Build the production bundle
RUN npm run build

# Stage 2: Serve with Nginx
FROM nginx:alpine

# Copy the build artifacts from the builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy the custom Nginx configuration to handle React Router history fallback
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port 80
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
