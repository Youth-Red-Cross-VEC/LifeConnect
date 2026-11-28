import AdminBase from "./AdminBase";
import AsyncState from "../components/AsyncState";
import { useApiData } from "../hooks/useApiData";
import { api } from "../services/api";
import { unwrapData, unwrapList } from "../services/unwrap";
import { dashboardMetrics } from "../services/adminMetrics";

const loadAnalytics = async (signal) => {
  const [summary, groups, months] = await Promise.all([api.getAdminAnalytics(signal), api.getDonorGroupStats(signal), api.getMonthlyRequestStats(signal)]);
  const source = unwrapData(summary, "Unable to load analytics.");
  return { ...dashboardMetrics(source), groups: unwrapData(groups, "Unable to load donor groups."),
    months: unwrapList(months, "Unable to load monthly requests."), statuses: source.requests };
};
const EMPTY_ANALYTICS = { groups: {}, months: [], statuses: {} };

export default function AnalyticsAdmin() {
  const { data, isLoading, error, reload } = useApiData(loadAnalytics, {
    initial: EMPTY_ANALYTICS,
    errorMessage: "Error connecting to analytics API.",
  });

  return (
    <AdminBase active="analytics">
      <style>{`
        .analytics-container {
          max-width: 1200px;
          margin: auto;
        }

        .analytics-container h1 {
          text-align: center;
          color: #333;
          margin-bottom: 30px;
          font-size: 2rem;
          font-weight: bold;
        }

        .summary-stats {
          display: flex;
          justify-content: space-around;
          margin-bottom: 40px;
          gap: 20px;
          flex-wrap: wrap;
        }

        .stat {
          background-color: #fff;
          padding: 20px;
          border-radius: 8px;
          box-shadow: 0 2px 5px rgba(0, 0, 0, 0.1);
          text-align: center;
          flex: 1;
          min-width: 200px;
        }

        .stat h3 {
          font-size: 18px;
          color: #bf0001;
          margin-bottom: 10px;
          font-weight: bold;
        }

        .stat p {
          font-size: 32px;
          color: #333;
          font-weight: bold;
          margin: 0;
        }

        .analytics-charts {
          display: flex;
          justify-content: space-between;
          margin-top: 40px;
          gap: 20px;
          flex-wrap: wrap;
        }

        .chart {
          flex: 1;
          min-width: 300px;
          text-align: center;
          background-color: #fff;
          padding: 20px;
          border-radius: 8px;
          box-shadow: 0 2px 5px rgba(0, 0, 0, 0.1);
        }

        .chart h3 {
          color: #bf0001;
          margin-bottom: 15px;
          font-size: 1.2rem;
          font-weight: bold;
        }

        .chart img {
          width: 100%;
          max-width: 350px;
          height: auto;
          border-radius: 8px;
          box-sizing: border-box;
          margin: 0 auto;
          display: block;
        }

        @media (max-width: 768px) {
          .summary-stats {
            flex-direction: column;
          }

          .analytics-charts {
            flex-direction: column;
          }

          .chart {
            width: 100%;
          }
        }
      `}</style>

      <div className="analytics-container">
        <h1>Admin Analytics</h1>

        <AsyncState isLoading={isLoading} error={error} onRetry={reload} loadingText="Loading analytics data..." skeleton="cards">
          <>
            <div className="summary-stats">
              <div className="stat">
                <h3>Total Hospitals</h3>
                <p>{data.hospital_count}</p>
              </div>
              <div className="stat">
                <h3>Registered Donors</h3>
                <p>{data.total_donors}</p>
              </div>
              <div className="stat">
                <h3>Blood Requests</h3>
                <p>{data.total_requests}</p>
              </div>
            </div>

            <div className="analytics-charts">
              <section className="chart">
                <h3>Donor Analytics by Blood Group</h3>
                <table><thead><tr><th>Blood Group</th><th>Total Donors</th><th>Active Donors</th></tr></thead>
                  <tbody>{Object.entries(data.groups).map(([group, counts]) => <tr key={group}><td>{group}</td><td>{counts.total}</td><td>{counts.active}</td></tr>)}</tbody></table>
                {Object.keys(data.groups).length === 0 && <p>No donor records.</p>}
              </section>
              <section className="chart">
                <h3>Blood Request Status Distribution</h3>
                <table><thead><tr><th>Status</th><th>Requests</th></tr></thead><tbody>
                  {Object.entries(data.statuses).filter(([key]) => key !== "total").map(([key, count]) => <tr key={key}><td>{key}</td><td>{count}</td></tr>)}
                </tbody></table>
              </section>
              <section className="chart">
                <h3>Monthly Blood Requests (Last 12 Months)</h3>
                <table><thead><tr><th>Month</th><th>Requests</th></tr></thead><tbody>
                  {data.months.map(row => <tr key={`${row.year}-${row.month}`}><td>{row.year}-{String(row.month).padStart(2, "0")}</td><td>{row.count}</td></tr>)}
                </tbody></table>
                {data.months.length === 0 && <p>No requests in this period.</p>}
              </section>
            </div>
          </>
        </AsyncState>
      </div>
    </AdminBase>
  );
}
