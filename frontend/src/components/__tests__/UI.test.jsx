import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import BrandLogo from "../BrandLogo";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  PageHeader,
  Select,
  Skeleton,
  Table,
  Tabs,
} from "../UI";

describe("Design System UI Primitives", () => {
  it("renders BrandLogo with accessible wordmark", () => {
    render(<BrandLogo size="md" />);
    expect(screen.getByText("SmartHire AI")).toBeInTheDocument();
  });

  it("renders Button variants, loading state, and click handler", () => {
    const onClick = vi.fn();
    render(
      <Button variant="primary" onClick={onClick}>
        Continue
      </Button>
    );
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("renders Input, Select, Card, Badge, PageHeader, and Tabs interactions", () => {
    const onTabChange = vi.fn();
    render(
      <div>
        <PageHeader
          eyebrow="OVERVIEW"
          title="Candidate Workspace"
          description="Track mock interviews and resume readiness."
          badge={<Badge variant="blue">Active</Badge>}
        />
        <Card>
          <Input id="role-input" label="Target Role" placeholder="Backend Engineer" />
          <Select
            id="track-select"
            label="Track"
            options={[
              { value: "technical", label: "Technical" },
              { value: "behavioral", label: "Behavioral" },
            ]}
          />
          <Tabs
            tabs={[
              { id: "overview", label: "Overview", count: 2 },
              { id: "history", label: "History" },
            ]}
            activeTab="overview"
            onChange={onTabChange}
          />
        </Card>
      </div>
    );

    expect(screen.getByText("Candidate Workspace")).toBeInTheDocument();
    expect(screen.getByLabelText("Target Role")).toBeInTheDocument();
    expect(screen.getByLabelText("Track")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "History" }));
    expect(onTabChange).toHaveBeenCalledWith("history");
  });

  it("renders EmptyState, ErrorState retry, Skeleton, Table, and Modal", () => {
    const onRetry = vi.fn();
    const onClose = vi.fn();
    render(
      <div>
        <EmptyState title="No sessions yet" description="Start a mock interview." />
        <ErrorState message="Request timed out." onRetry={onRetry} />
        <Skeleton className="h-5 w-24" />
        <Table
          columns={[{ key: "name", label: "Candidate" }]}
          data={[{ id: "1", name: "Aarav Patel" }]}
        />
        <Modal isOpen title="Confirm Action" onClose={onClose}>
          <p>Review details</p>
        </Modal>
      </div>
    );

    expect(screen.getByText("No sessions yet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Aarav Patel")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Confirm Action" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close modal" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
