FROM node:18-alpine
WORKDIR /app
RUN apk add --no-cache git python3 make g++
COPY package.json ./
RUN npm install
COPY . .
EXPOSE 8545
CMD ["npx", "hardhat", "node", "--hostname", "0.0.0.0"]
