import React from 'react';
import { Link } from 'react-router-dom';
import { Compass } from 'lucide-react';
import { EmptyState } from '../components/ui';

export const NotFoundPage: React.FC = () => (
  <EmptyState
    icon={<Compass size={22} />}
    title="Page not found"
    description="The requested route does not exist in ResearchMind. Start a new literature review, open an existing project, or browse the Evaluation Lab."
    action={
      <div style={{ display: 'flex', gap: 'var(--space-2)', flexWrap: 'wrap', justifyContent: 'center' }}>
        <Link to="/research/new" className="rm-btn rm-btn-primary rm-btn-sm">
          New Research
        </Link>
        <Link to="/projects" className="rm-btn rm-btn-secondary rm-btn-sm">
          My Research
        </Link>
        <Link to="/evaluation" className="rm-btn rm-btn-secondary rm-btn-sm">
          Evaluation Lab
        </Link>
      </div>
    }
  />
);
