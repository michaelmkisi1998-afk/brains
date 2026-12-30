// What Railway runs. Nothing here takes effect until someone runs "railway config apply".
// Secrets are never here: preserve() keeps what was typed into Railway. See docs/deploy.md.
import { defineRailway, preserve, project, redis, service } from 'railway/iac';

const REGION = 'europe-west4-drams3a'; // Amsterdam.
const GB = 1_000_000_000;
const here = { [REGION]: 1 };
const API = 'http://api.railway.internal:8000';

const dockerfile = (dockerfilePath: string) => ({ builder: 'DOCKERFILE' as const, dockerfilePath });
const most = (memoryGB: number, cpu: number) => ({
  limitOverride: { containers: { cpu, memoryBytes: memoryGB * GB } },
});
const keep = (...names: string[]) => Object.fromEntries(names.map((name) => [name, preserve()]));

export default defineRailway(() => {
  const queue = redis('redis', { region: REGION });
  const shared = {
    BRAINS_ENVIRONMENT: 'production',
    BRAINS_ADDRESS_HEADER: 'x-real-ip',
    BRAINS_FILES_PUBLIC_URL: '',
    BRAINS_FILES_BUCKET: 'brains-files',
    BRAINS_REDIS_URL: queue.env.REDIS_URL,
    ...keep('BRAINS_WEB_ADDRESS', 'BRAINS_DATABASE_URL', 'BRAINS_VIEW_URL'),
    ...keep('BRAINS_ENCRYPTION_KEY', 'BRAINS_SCHEDULE_SECRET', 'BRAINS_MAIL_URL'),
    ...keep('BRAINS_MAIL_FROM', 'BRAINS_FILES_URL', 'BRAINS_FILES_KEY', 'BRAINS_FILES_SECRET'),
  };
  // Virus scans, the AI and deletion for good all run there. The quick jobs need none of it.
  const forSlow = {
    BRAINS_SANDBOX: 'modal',
    ...keep('BRAINS_PRIVACY_URL', 'BRAINS_AI_KEY', 'BRAINS_SANDBOX_IMAGE'),
    ...keep('BRAINS_MODAL_TOKEN_ID', 'BRAINS_MODAL_TOKEN_SECRET'),
  };

  // The only one that faces the internet. It holds no key.
  const web = service('web', {
    build: dockerfile('web/Dockerfile'),
    healthcheck: '/api/health', // Through the site to the API, so it proves both.
    healthcheckTimeout: 120,
    replicas: here,
    deploy: { ...most(1, 1), restartPolicyType: 'ALWAYS' },
    env: { BRAINS_API_URL: API, PORT: '3000', ...keep('BRAINS_FILES_URL') },
  });

  // Never give this one a domain. It would refuse to start.
  const api = service('api', {
    build: dockerfile('api/Dockerfile'),
    healthcheck: '/api/health',
    healthcheckTimeout: 120,
    replicas: here,
    deploy: { ...most(1, 1), restartPolicyType: 'ALWAYS', drainingSeconds: 30 },
    env: { ...shared, PORT: '8000' },
  });

  // Celery ends a job that hangs: first politely, so that it is written down, then for good.
  const worker = (queue: 'quick' | 'slow', politely: number, atMost: number, side: number) =>
    service(`worker-${queue}`, {
      build: dockerfile('api/Dockerfile'),
      start: [
        `celery -A worker worker --pool prefork --concurrency ${side} --queues ${queue}`,
        `--hostname ${queue}@%h --loglevel WARNING --max-tasks-per-child 50`,
        `--soft-time-limit ${politely} --time-limit ${atMost}`,
      ].join(' '),
      replicas: here,
      deploy: { ...most(1.5, 1), restartPolicyType: 'ALWAYS', drainingSeconds: 60 },
      env: { ...shared, BRAINS_WORKER: queue, ...(queue === 'slow' ? forSlow : {}) },
    });

  // Started by hand before each release. The only one with the owner's connection.
  const migrate = service('migrate', {
    build: dockerfile('api/Dockerfile'),
    start: 'python migrate.py',
    replicas: here,
    deploy: { ...most(1, 1), restartPolicyType: 'NEVER' },
    env: { BRAINS_ENVIRONMENT: 'production', ...keep('BRAINS_MIGRATION_URL') },
  });

  // Times are in UTC. Tanzania is three hours ahead.
  const clock = (name: 'hourly' | 'daily', cronSchedule: string) =>
    service(name, {
      build: dockerfile('api/Dockerfile'),
      start: `python scheduled.py ${name}`,
      replicas: here,
      deploy: { ...most(0.5, 0.5), restartPolicyType: 'NEVER', cronSchedule },
      env: { BRAINS_API_URL: API, ...keep('BRAINS_SCHEDULE_SECRET') },
    });
  const backup = service('backup', {
    build: dockerfile('scripts/backup/Dockerfile'),
    start: 'sh /opt/backup/backup.sh',
    replicas: here,
    deploy: { ...most(1, 1), restartPolicyType: 'NEVER', cronSchedule: '30 0 * * *' },
    env: {
      BRAINS_API_URL: API,
      BRAINS_BACKUP_BUCKET: 'brains-backups',
      ...keep('BRAINS_SCHEDULE_SECRET', 'BRAINS_BACKUP_URL', 'BRAINS_BACKUP_RECIPIENT'),
      ...keep('BRAINS_FILES_URL', 'BRAINS_BACKUP_KEY', 'BRAINS_BACKUP_SECRET'),
    },
  });

  return project('brains', {
    resources: [
      ...[web, api, worker('quick', 150, 180, 1), worker('slow', 1740, 1800, 2), queue],
      ...[migrate, clock('hourly', '7 * * * *'), clock('daily', '15 1 * * *'), backup],
    ],
  });
});
